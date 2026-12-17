"""GPU rendering for one shared solar system.

Meshes, textures, and shader programs are created once. A frame writes a
linear HDR image, blurs only the bright parts, and tone-maps that into the
caller's framebuffer so every monitor shares one exposure.
"""

from __future__ import annotations

from pathlib import Path

import zlib

import numpy as np
import pygame

import moderngl

from bodies import SolarSystem, sun_position
from camera import Journey, Pose, destination_time
from geometry import extract_planes, irregular_mesh, ring_mesh, rock_mesh, scale_matrix, sphere_in_frustum, sphere_mesh, translation
from stars import build_stars
from system import BELT_INNER, BELT_OUTER, BODIES, ROOT, BodySpec, verify_assets

MODES = {"sun": 0, "planet": 1, "earth": 2, "venus": 3, "titan": 4, "cloud": 5}
AMBIENT = (0.02, 0.022, 0.03)
SRGB = 0x8C43
GAS = {"jupiter", "saturn", "uranus", "neptune"}
EXPOSURE = 1.25
BLOOM_THRESHOLD = 2.6
BLOOM_STRENGTH = 0.16
ROCK_SEEDS = (11, 29, 47, 71, 97)


class Engine:
    """Draw the journey, then tone-map into ``target`` or the default framebuffer."""

    def __init__(self, ctx: moderngl.Context, root: Path | None = None, speed: float = 1.0, destination: str | None = None) -> None:
        self.ctx = ctx
        self.root = ROOT if root is None else Path(root)
        verify_assets(self.root)
        if not pygame.get_init():
            pygame.init()
        self.system = SolarSystem()
        self.journey = Journey(self.system, speed=speed, destination=destination)
        self.pose: Pose = self.journey.pose(1.0 / 60.0)
        self.shader_dir = self.root / "shaders"
        self.body_prog = self._program("body.vert", "body.frag")
        self.atmo_prog = self._program("body.vert", "atmosphere.frag")
        self.ring_prog = self._program("ring.vert", "ring.frag")
        self.star_prog = self._program("star.vert", "star.frag")
        self.rock_prog = self._program("rock.vert", "rock.frag")
        self.sky_prog = self._program("body.vert", "sky.frag")
        self.bright_prog = self._program("post.vert", "bright.frag")
        self.blur_prog = self._program("post.vert", "blur.frag")
        self.tonemap_prog = self._program("post.vert", "tonemap.frag")
        self._buffers: list[moderngl.Buffer] = []
        sphere_vertices, sphere_indices = sphere_mesh(128, 256)
        self.sphere_body = self._mesh(self.body_prog, sphere_vertices, sphere_indices)
        self.sphere_atmo = self._mesh(self.atmo_prog, sphere_vertices, sphere_indices)
        self.sky_vao = self._mesh(self.sky_prog, sphere_vertices, sphere_indices)
        ring_vertices, ring_indices = ring_mesh(1.18, 2.32, 384)
        self.ring_draw = self._mesh(self.ring_prog, ring_vertices, ring_indices)
        self.irregular: dict[str, moderngl.VertexArray] = {}
        for spec in BODIES:
            if spec.irregular > 0.0:
                vertices, indices = irregular_mesh(48, 72, seed=zlib.crc32(spec.name.encode()) & 0xFFFF, amplitude=spec.irregular)
                self.irregular[spec.name] = self._mesh(self.body_prog, vertices, indices)
        self._build_asteroids()
        distant, near = build_stars()
        self.far_count = int(distant.shape[0])
        self.near_count = int(near.shape[0])
        self.star_far = ctx.vertex_array(self.star_prog, [(self._buffer(distant), "3f 3f 1f", "in_position", "in_color", "in_size")])
        self.star_near = ctx.vertex_array(self.star_prog, [(self._buffer(near), "3f 3f 1f", "in_position", "in_color", "in_size")])
        triangle = np.array([-1.0, -1.0, 3.0, -1.0, -1.0, 3.0], dtype=np.float32)
        self._triangle = self._buffer(triangle)
        self.bright_vao = ctx.vertex_array(self.bright_prog, [(self._triangle, "2f", "in_pos")])
        self.blur_vao = ctx.vertex_array(self.blur_prog, [(self._triangle, "2f", "in_pos")])
        self.tonemap_vao = ctx.vertex_array(self.tonemap_prog, [(self._triangle, "2f", "in_pos")])
        self.textures: dict[str, moderngl.Texture] = {}
        self.white = ctx.texture((1, 1), 4, bytes((255, 255, 255, 255)), internal_format=SRGB)
        self.white.filter = (moderngl.LINEAR, moderngl.LINEAR)
        for spec in BODIES:
            for relative in (spec.texture, spec.night, spec.clouds, spec.ring_texture):
                if relative:
                    self._texture(relative)
        self._write_asteroids(self.journey.time)
        self._frame_size: tuple[int, int] | None = None
        self._hdr_color = None
        self._hdr_depth = None
        self._hdr_fbo = None
        self._bloom_a = None
        self._bloom_b = None
        self._fbo_a = None
        self._fbo_b = None
        self._bloom_size = (1, 1)
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.ctx.enable(moderngl.CULL_FACE)
        self.ctx.enable(moderngl.PROGRAM_POINT_SIZE)

    def update(self, dt: float) -> None:
        self.pose = self.journey.advance(dt)
        self._write_asteroids(self.journey.time)

    def render(self, viewports, pose: Pose | None = None, target=None) -> None:
        pose = self.pose if pose is None else pose
        if not viewports:
            return
        width = max(viewport.x + viewport.width for viewport in viewports)
        height = max(viewport.y + viewport.height for viewport in viewports)
        self._ensure_targets(width, height)
        self._hdr_fbo.use()
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.ctx.scissor = None
        self.ctx.viewport = (0, 0, width, height)
        self.ctx.clear(0.0, 0.0, 0.0, 1.0, depth=1.0)
        time = self.journey.time
        for viewport in viewports:
            self.ctx.viewport = (viewport.x, viewport.y, viewport.width, viewport.height)
            self.ctx.scissor = (viewport.x, viewport.y, viewport.width, viewport.height)
            self._draw_view(viewport.projection, pose, time)
        self.ctx.scissor = None
        self._present(self.ctx.screen if target is None else target)

    def _draw_view(self, projection: np.ndarray, pose: Pose, time: float) -> None:
        view = pose.view
        view_proj = projection @ view
        self._draw_sky(projection, view, pose.position)
        self._draw_stars(view_proj, pose.position)
        self.ctx.disable(moderngl.BLEND)
        self.ctx.depth_mask = True
        self.ctx.enable(moderngl.CULL_FACE)
        self.ctx.cull_face = "back"
        self._draw_asteroids(view_proj, pose.position)
        for spec in BODIES:
            center = self.system.position(spec.name, time)
            reach = spec.radius * (spec.atmosphere_height if spec.atmosphere or spec.shader == "sun" else 1.0)
            if spec.rings:
                reach = max(reach, spec.radius * spec.rings[1])
            if not self._visible(center, reach, view_proj):
                continue
            self._draw_body(spec, time, view, projection, pose.position)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.depth_mask = False
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        for spec in BODIES:
            if spec.rings and spec.ring_texture:
                self._draw_rings(spec, time, view, projection, pose.position)
            if spec.clouds and spec.shader == "earth":
                self._draw_clouds(spec, time, view, projection, pose.position)
        self.ctx.blend_func = moderngl.ONE, moderngl.ONE
        for spec in BODIES:
            if spec.atmosphere is not None:
                center = self.system.position(spec.name, time)
                if self._visible(center, spec.radius * spec.atmosphere_height, view_proj):
                    self._draw_atmosphere(
                        spec,
                        time,
                        view,
                        projection,
                        pose.position,
                        spec.atmosphere_height,
                        spec.atmosphere,
                        spec.atmosphere_strength,
                        spec.atmosphere_power,
                        spec.atmosphere_mie,
                    )
        sun = self.system.by_name["sun"]
        if self._visible(sun_position(), sun.radius * 3.2, view_proj):
            self._draw_atmosphere(sun, time, view, projection, pose.position, 1.8, (4.2, 1.5, 0.35), 1.15, 2.2, 0.8, corona=1.0)
            self._draw_atmosphere(sun, time, view, projection, pose.position, 3.4, (1.8, 0.45, 0.08), 0.55, 1.6, 0.35, corona=1.0)
        self.ctx.depth_mask = True
        self.ctx.disable(moderngl.BLEND)
        self.ctx.enable(moderngl.CULL_FACE)

    def _draw_sky(self, projection: np.ndarray, view: np.ndarray, camera: np.ndarray) -> None:
        model = translation(camera) @ scale_matrix(4500.0)
        program = self.sky_prog
        program["u_mvp"].write(self._f32(projection @ view @ model))
        program["u_model"].write(self._f32(model))
        program["u_normal_mat"].write(self._f32(np.eye(3)))
        program["u_camera"].value = tuple(float(v) for v in camera)
        self.ctx.disable(moderngl.BLEND)
        self.ctx.enable(moderngl.CULL_FACE)
        self.ctx.cull_face = "front"
        self.ctx.depth_mask = False
        self.sky_vao.render()
        self.ctx.depth_mask = True
        self.ctx.cull_face = "back"

    def _draw_stars(self, view_proj: np.ndarray, camera: np.ndarray) -> None:
        self.ctx.disable(moderngl.CULL_FACE)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.ONE, moderngl.ONE
        self.ctx.depth_mask = False
        program = self.star_prog
        program["u_view_proj"].write(self._f32(view_proj))
        program["u_camera"].value = tuple(float(v) for v in camera)
        program["u_lock_radius"].value = 3800.0
        self.star_far.render(moderngl.POINTS, vertices=self.far_count)
        program["u_lock_radius"].value = 0.0
        self.star_near.render(moderngl.POINTS, vertices=self.near_count)
        self.ctx.depth_mask = True
        self.ctx.disable(moderngl.BLEND)

    def _draw_asteroids(self, view_proj: np.ndarray, camera: np.ndarray) -> None:
        radial = float(np.hypot(camera[0], camera[2]))
        if abs(radial - (BELT_INNER + BELT_OUTER) * 0.5) > 140.0:
            return
        self.rock_prog["u_view_proj"].write(self._f32(view_proj))
        self.rock_prog["u_light_pos"].value = tuple(float(v) for v in sun_position())
        self.rock_prog["u_ambient"].value = AMBIENT
        for group in self.rock_groups:
            group["vao"].render(moderngl.TRIANGLES, instances=group["count"])

    def _draw_body(self, spec: BodySpec, time: float, view: np.ndarray, projection: np.ndarray, camera: np.ndarray) -> None:
        model = self.system.model(spec.name, time)
        rotation = self.system.rotation(spec.name, time)
        program = self.body_prog
        program["u_mvp"].write(self._f32(projection @ view @ model))
        program["u_model"].write(self._f32(model))
        program["u_normal_mat"].write(self._f32(rotation))
        program["u_light_pos"].value = tuple(float(v) for v in sun_position())
        program["u_camera"].value = tuple(float(v) for v in camera)
        program["u_ambient"].value = AMBIENT
        program["u_time"].value = float(time)
        program["u_specular"].value = float(spec.specular)
        program["u_wrap"].value = 0.08 if spec.name in GAS else 0.04 if spec.shader == "venus" else 0.015
        program["u_mode"].value = MODES.get(spec.shader, 1)
        program["u_has_rings"].value = 1 if spec.rings else 0
        center = self.system.position(spec.name, time)
        program["u_center"].value = tuple(float(v) for v in center)
        axis = self.system.axis(spec.name, time)
        program["u_axis"].value = tuple(float(v) for v in axis)
        if spec.rings:
            program["u_ring_inner"].value = float(spec.radius * spec.rings[0])
            program["u_ring_outer"].value = float(spec.radius * spec.rings[1])
        else:
            program["u_ring_inner"].value = 0.0
            program["u_ring_outer"].value = 0.0
        self._bind(program, "u_day", spec.texture, 0)
        self._bind(program, "u_night", spec.night, 1)
        self._bind(program, "u_clouds", spec.clouds, 2)
        vao = self.irregular.get(spec.name, self.sphere_body)
        vao.render()

    def _draw_clouds(self, spec: BodySpec, time: float, view: np.ndarray, projection: np.ndarray, camera: np.ndarray) -> None:
        model = self.system.model(spec.name, time, radius_scale=1.012, clouds=True)
        rotation = self.system.rotation(spec.name, time, clouds=True)
        program = self.body_prog
        program["u_mvp"].write(self._f32(projection @ view @ model))
        program["u_model"].write(self._f32(model))
        program["u_normal_mat"].write(self._f32(rotation))
        program["u_mode"].value = 5
        program["u_time"].value = float(time)
        program["u_camera"].value = tuple(float(v) for v in camera)
        program["u_light_pos"].value = tuple(float(v) for v in sun_position())
        program["u_wrap"].value = 0.015
        program["u_ambient"].value = AMBIENT
        program["u_has_rings"].value = 0
        program["u_specular"].value = 0.0
        program["u_center"].value = (0.0, 0.0, 0.0)
        program["u_axis"].value = (0.0, 1.0, 0.0)
        program["u_ring_inner"].value = 0.0
        program["u_ring_outer"].value = 0.0
        self._bind(program, "u_clouds", spec.clouds, 2)
        self._bind(program, "u_day", spec.texture, 0)
        self._bind(program, "u_night", None, 1)
        self.sphere_body.render()

    def _draw_rings(self, spec: BodySpec, time: float, view: np.ndarray, projection: np.ndarray, camera: np.ndarray) -> None:
        self.ctx.disable(moderngl.CULL_FACE)
        model = self.system.model(spec.name, time)
        rotation = self.system.rotation(spec.name, time)
        program = self.ring_prog
        program["u_mvp"].write(self._f32(projection @ view @ model))
        program["u_model"].write(self._f32(model))
        program["u_normal_mat"].write(self._f32(rotation))
        program["u_light_pos"].value = tuple(float(v) for v in sun_position())
        program["u_camera"].value = tuple(float(v) for v in camera)
        center = self.system.position(spec.name, time)
        program["u_center"].value = tuple(float(v) for v in center)
        program["u_planet_radius"].value = float(spec.radius)
        program["u_inner"].value = float(spec.rings[0])
        program["u_outer"].value = float(spec.rings[1])
        self._texture(spec.ring_texture).use(location=0)
        program["u_ring"].value = 0
        self.ring_draw.render()
        self.ctx.enable(moderngl.CULL_FACE)

    def _draw_atmosphere(self, spec, time, view, projection, camera, height, color, strength, power, mie, corona: float = 0.0) -> None:
        model = self.system.model(spec.name, time, radius_scale=height)
        rotation = self.system.rotation(spec.name, time)
        program = self.atmo_prog
        program["u_mvp"].write(self._f32(projection @ view @ model))
        program["u_model"].write(self._f32(model))
        program["u_normal_mat"].write(self._f32(rotation))
        program["u_light_pos"].value = tuple(float(v) for v in sun_position())
        program["u_camera"].value = tuple(float(v) for v in camera)
        center = self.system.position(spec.name, time)
        program["u_center"].value = tuple(float(v) for v in center)
        program["u_color"].value = tuple(float(v) for v in color)
        program["u_strength"].value = float(strength)
        program["u_power"].value = float(power)
        program["u_mie"].value = float(mie)
        program["u_body_radius"].value = float(spec.radius)
        program["u_corona"].value = float(corona)
        self.ctx.cull_face = "back"
        self.sphere_atmo.render()

    def _present(self, target) -> None:
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.disable(moderngl.BLEND)
        width, height = self._bloom_size
        self._fbo_a.use()
        self.ctx.viewport = (0, 0, width, height)
        self._hdr_color.use(location=0)
        self.bright_prog["u_hdr"].value = 0
        self.bright_prog["u_threshold"].value = BLOOM_THRESHOLD
        self.bright_vao.render(moderngl.TRIANGLES)
        horizontal = (1.0 / width, 0.0)
        vertical = (0.0, 1.0 / height)
        for _ in range(2):
            self._fbo_b.use()
            self._bloom_a.use(location=0)
            self.blur_prog["u_image"].value = 0
            self.blur_prog["u_direction"].value = horizontal
            self.blur_vao.render(moderngl.TRIANGLES)
            self._fbo_a.use()
            self._bloom_b.use(location=0)
            self.blur_prog["u_direction"].value = vertical
            self.blur_vao.render(moderngl.TRIANGLES)
        target.use()
        frame_w, frame_h = self._frame_size
        self.ctx.viewport = (0, 0, frame_w, frame_h)
        self._hdr_color.use(location=0)
        self._bloom_a.use(location=1)
        self.tonemap_prog["u_hdr"].value = 0
        self.tonemap_prog["u_bloom"].value = 1
        self.tonemap_prog["u_exposure"].value = EXPOSURE
        self.tonemap_prog["u_bloom_strength"].value = BLOOM_STRENGTH
        self.tonemap_vao.render(moderngl.TRIANGLES)
        self.ctx.enable(moderngl.DEPTH_TEST)

    def _ensure_targets(self, width: int, height: int) -> None:
        if self._frame_size == (width, height):
            return
        self._release_targets()
        self._frame_size = (width, height)
        self._hdr_color = self.ctx.texture((width, height), 4, dtype="f2")
        self._hdr_color.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self._hdr_color.repeat_x = False
        self._hdr_color.repeat_y = False
        self._hdr_depth = self.ctx.depth_renderbuffer((width, height))
        self._hdr_fbo = self.ctx.framebuffer(color_attachments=[self._hdr_color], depth_attachment=self._hdr_depth)
        bloom_w = max(1, width // 4)
        bloom_h = max(1, height // 4)
        self._bloom_size = (bloom_w, bloom_h)
        self._bloom_a = self.ctx.texture((bloom_w, bloom_h), 4, dtype="f2")
        self._bloom_b = self.ctx.texture((bloom_w, bloom_h), 4, dtype="f2")
        for texture in (self._bloom_a, self._bloom_b):
            texture.filter = (moderngl.LINEAR, moderngl.LINEAR)
            texture.repeat_x = False
            texture.repeat_y = False
        self._fbo_a = self.ctx.framebuffer(color_attachments=[self._bloom_a])
        self._fbo_b = self.ctx.framebuffer(color_attachments=[self._bloom_b])

    def _release_targets(self) -> None:
        for item in (self._hdr_fbo, self._hdr_color, self._hdr_depth, self._fbo_a, self._fbo_b, self._bloom_a, self._bloom_b):
            if item is not None:
                item.release()
        self._hdr_fbo = self._hdr_color = self._hdr_depth = None
        self._fbo_a = self._fbo_b = self._bloom_a = self._bloom_b = None

    def _visible(self, center: np.ndarray, radius: float, view_proj: np.ndarray) -> bool:
        return sphere_in_frustum(extract_planes(view_proj), center, radius)

    def _bind(self, program, name: str, relative: str | None, unit: int) -> None:
        texture = self.white if not relative else self._texture(relative)
        texture.use(location=unit)
        program[name].value = unit

    def _texture(self, relative: str) -> moderngl.Texture:
        cached = self.textures.get(relative)
        if cached is not None:
            return cached
        surface = pygame.image.load(str(self.root / relative))
        data = pygame.image.tobytes(surface, "RGBA", True)
        texture = self.ctx.texture(surface.get_size(), 4, data, internal_format=SRGB)
        texture.build_mipmaps()
        texture.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        texture.repeat_x = True
        texture.repeat_y = False
        limit = getattr(self.ctx, "max_anisotropy", 1.0) or 1.0
        try:
            texture.anisotropy = float(min(8.0, limit))
        except (AttributeError, moderngl.Error):
            pass
        self.textures[relative] = texture
        return texture

    def _build_asteroids(self) -> None:
        count = 640
        rng = np.random.default_rng(5)
        angle = rng.uniform(0.0, 2.0 * np.pi, count)
        clump = rng.integers(0, 8, count)
        angle = angle + clump * 0.04
        mix = rng.beta(1.7, 1.7, count)
        radius = BELT_INNER + (BELT_OUTER - BELT_INNER) * mix + rng.normal(0.0, 10.0, count)
        radius = np.clip(radius, BELT_INNER, BELT_OUTER)
        height = rng.uniform(-16.0, 16.0, count)
        lane = (height > 2.0) & (height < 10.0)
        height[lane] = np.where(height[lane] > 6.0, height[lane] + 8.0, height[lane] - 8.0)
        scale = rng.uniform(0.55, 2.2, count)
        # A local swarm around the belt flyby, so the passage has depth instead of a few distant specks.
        visit = destination_time("belt", "flyby", 0.5)
        swarm = 260
        angle[:swarm] = (0.35 + visit * 0.004) + rng.normal(0.0, 0.09, swarm)
        radius[:swarm] = np.clip(rng.normal((BELT_INNER + BELT_OUTER) * 0.5, 22.0, swarm), BELT_INNER, BELT_OUTER)
        swarm_height = rng.uniform(-18.0, 20.0, swarm)
        close = (swarm_height > 11.0) & (swarm_height < 18.0)
        swarm_height[close] = np.where(swarm_height[close] > 14.0, swarm_height[close] + 8.0, swarm_height[close] - 8.0)
        height[:swarm] = swarm_height
        scale[:swarm] = rng.uniform(1.4, 7.5, swarm)
        sx = scale * rng.uniform(0.62, 1.25, count)
        sy = scale * rng.uniform(0.48, 1.05, count)
        sz = scale * rng.uniform(0.62, 1.35, count)
        gray = rng.uniform(0.22, 0.48, count)
        color = np.stack(
            (
                gray * rng.uniform(1.02, 1.32, count),
                gray * rng.uniform(0.78, 0.98, count),
                gray * rng.uniform(0.58, 0.82, count),
            ),
            axis=1,
        ).astype(np.float32)
        basis = _random_bases(rng, count)
        meshes = []
        for seed in ROCK_SEEDS:
            vertices, indices = rock_mesh(seed)
            meshes.append((self._buffer(vertices), self._buffer(indices), int(len(indices))))
        self.rock_groups = []
        for mesh_index, (vbo, ibo, index_count) in enumerate(meshes):
            chosen = np.arange(count)[mesh_index:: len(meshes)]
            group = {
                "count": int(chosen.size),
                "angle": angle[chosen].astype(np.float64),
                "radius": radius[chosen].astype(np.float64),
                "y": height[chosen].astype(np.float64),
                "sx": sx[chosen].astype(np.float64),
                "sy": sy[chosen].astype(np.float64),
                "sz": sz[chosen].astype(np.float64),
                "spin": rng.uniform(0.12, 0.85, chosen.size).astype(np.float64),
                "basis": basis[chosen],
                "color": color[chosen],
                "data": np.zeros((chosen.size, 20), dtype=np.float32),
            }
            group["buffer"] = self.ctx.buffer(reserve=group["data"].nbytes)
            group["vao"] = self.ctx.vertex_array(
                self.rock_prog,
                [
                    (vbo, "3f 3f 8x", "in_position", "in_normal"),
                    (group["buffer"], "4f 4f 4f 4f 4f /i", "in_col0", "in_col1", "in_col2", "in_col3", "in_color"),
                ],
                ibo,
            )
            group["index_count"] = index_count
            self.rock_groups.append(group)

    def _write_asteroids(self, time: float) -> None:
        for group in self.rock_groups:
            angle = group["angle"] + time * 0.008
            spin = time * group["spin"]
            cos_s = np.cos(spin)
            sin_s = np.sin(spin)
            basis = group["basis"]
            rotated = _yaw(cos_s, sin_s, basis)
            sx = group["sx"]
            sy = group["sy"]
            sz = group["sz"]
            data = group["data"]
            data[:, 0] = rotated[:, 0, 0] * sx
            data[:, 1] = rotated[:, 1, 0] * sx
            data[:, 2] = rotated[:, 2, 0] * sx
            data[:, 4] = rotated[:, 0, 1] * sy
            data[:, 5] = rotated[:, 1, 1] * sy
            data[:, 6] = rotated[:, 2, 1] * sy
            data[:, 8] = rotated[:, 0, 2] * sz
            data[:, 9] = rotated[:, 1, 2] * sz
            data[:, 10] = rotated[:, 2, 2] * sz
            data[:, 12] = np.cos(angle) * group["radius"]
            data[:, 13] = group["y"]
            data[:, 14] = np.sin(angle) * group["radius"]
            data[:, 15] = 1.0
            data[:, 16:19] = group["color"]
            data[:, 19] = 1.0
            group["buffer"].write(data.tobytes())

    def _program(self, vertex: str, fragment: str) -> moderngl.Program:
        return self.ctx.program(
            vertex_shader=(self.shader_dir / vertex).read_text(encoding="utf-8"),
            fragment_shader=(self.shader_dir / fragment).read_text(encoding="utf-8"),
        )

    def _buffer(self, array: np.ndarray) -> moderngl.Buffer:
        buffer = self.ctx.buffer(np.ascontiguousarray(array).tobytes())
        self._buffers.append(buffer)
        return buffer

    def _mesh(self, program: moderngl.Program, vertices: np.ndarray, indices: np.ndarray) -> moderngl.VertexArray:
        return self.ctx.vertex_array(
            program,
            [(self._buffer(vertices), "3f 3f 2f", "in_position", "in_normal", "in_uv")],
            self._buffer(indices),
        )

    @staticmethod
    def _f32(matrix: np.ndarray) -> bytes:
        return np.ascontiguousarray(matrix.T, dtype=np.float32).tobytes()


def _random_bases(rng: np.random.Generator, count: int) -> np.ndarray:
    ax = rng.uniform(0.0, 2.0 * np.pi, count)
    ay = rng.uniform(0.0, 2.0 * np.pi, count)
    az = rng.uniform(0.0, 2.0 * np.pi, count)
    cx, sx = np.cos(ax), np.sin(ax)
    cy, sy = np.cos(ay), np.sin(ay)
    cz, sz = np.cos(az), np.sin(az)
    r00, r01, r02 = cy, sy * sx, sy * cx
    r10, r11, r12 = np.zeros(count), cx, -sx
    r20, r21, r22 = -sy, cy * sx, cy * cx
    basis = np.zeros((count, 3, 3), dtype=np.float64)
    basis[:, 0, 0] = cz * r00 - sz * r10
    basis[:, 0, 1] = cz * r01 - sz * r11
    basis[:, 0, 2] = cz * r02 - sz * r12
    basis[:, 1, 0] = sz * r00 + cz * r10
    basis[:, 1, 1] = sz * r01 + cz * r11
    basis[:, 1, 2] = sz * r02 + cz * r12
    basis[:, 2, 0] = r20
    basis[:, 2, 1] = r21
    basis[:, 2, 2] = r22
    return basis


def _yaw(cos_s: np.ndarray, sin_s: np.ndarray, basis: np.ndarray) -> np.ndarray:
    rotated = np.empty_like(basis)
    rotated[:, 0, :] = cos_s[:, None] * basis[:, 0, :] + sin_s[:, None] * basis[:, 2, :]
    rotated[:, 1, :] = basis[:, 1, :]
    rotated[:, 2, :] = -sin_s[:, None] * basis[:, 0, :] + cos_s[:, None] * basis[:, 2, :]
    return rotated
