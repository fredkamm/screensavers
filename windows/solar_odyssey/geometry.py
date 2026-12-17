"""Meshes and the small 3D math the journey shares.

Planet distances and sizes live in ``system``. This module only builds
geometry and transforms. A sphere keeps a duplicated meridian so the
equirectangular texture has a seam of vertices instead of a tear.
"""

from __future__ import annotations

import numpy as np

Vec3 = np.ndarray


def normalize(vector: Vec3) -> Vec3:
    """Return a unit-length copy. A zero vector stays zero."""
    length = float(np.linalg.norm(vector))
    if length <= 1e-12:
        return np.zeros(3, dtype=np.float64)
    return np.asarray(vector, dtype=np.float64) / length


def perspective(fov_y: float, aspect: float, near: float, far: float) -> np.ndarray:
    """Column-vector perspective matrix, stored row-major."""
    f = 1.0 / np.tan(fov_y * 0.5)
    matrix = np.zeros((4, 4), dtype=np.float64)
    matrix[0, 0] = f / aspect
    matrix[1, 1] = f
    matrix[2, 2] = (far + near) / (near - far)
    matrix[2, 3] = (2.0 * far * near) / (near - far)
    matrix[3, 2] = -1.0
    return matrix


def frustum(left: float, right: float, bottom: float, top: float, near: float, far: float) -> np.ndarray:
    """Asymmetric perspective frustum, the off-axis monitor projection."""
    matrix = np.zeros((4, 4), dtype=np.float64)
    matrix[0, 0] = (2.0 * near) / (right - left)
    matrix[1, 1] = (2.0 * near) / (top - bottom)
    matrix[0, 2] = (right + left) / (right - left)
    matrix[1, 2] = (top + bottom) / (top - bottom)
    matrix[2, 2] = -(far + near) / (far - near)
    matrix[2, 3] = -(2.0 * far * near) / (far - near)
    matrix[3, 2] = -1.0
    return matrix


def look_at(eye: Vec3, target: Vec3, up: Vec3) -> np.ndarray:
    """World-to-view matrix. The camera looks down its local -Z axis."""
    forward = normalize(np.asarray(target, dtype=np.float64) - np.asarray(eye, dtype=np.float64))
    world_up = np.asarray(up, dtype=np.float64)
    right = normalize(np.cross(forward, world_up))
    if float(np.linalg.norm(right)) <= 1e-8:
        world_up = np.array([1.0, 0.0, 0.0]) if abs(float(forward[1])) > 0.9 else np.array([0.0, 1.0, 0.0])
        right = normalize(np.cross(forward, world_up))
    camera_up = np.cross(right, forward)
    rotation = np.stack((right, camera_up, -forward))
    matrix = np.eye(4, dtype=np.float64)
    matrix[:3, :3] = rotation
    matrix[:3, 3] = -rotation @ np.asarray(eye, dtype=np.float64)
    return matrix


def rotation_x(angle: float) -> np.ndarray:
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)


def rotation_y(angle: float) -> np.ndarray:
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)


def translation(position: Vec3) -> np.ndarray:
    matrix = np.eye(4, dtype=np.float64)
    matrix[:3, 3] = np.asarray(position, dtype=np.float64)
    return matrix


def scale_matrix(factor: float) -> np.ndarray:
    matrix = np.eye(4, dtype=np.float64)
    matrix[0, 0] = matrix[1, 1] = matrix[2, 2] = factor
    return matrix


def model_matrix(position: Vec3, rotation: np.ndarray, radius: float) -> np.ndarray:
    """Translate, then rotate, then scale a unit mesh."""
    linear = np.eye(4, dtype=np.float64)
    linear[:3, :3] = np.asarray(rotation, dtype=np.float64) * radius
    linear[:3, 3] = np.asarray(position, dtype=np.float64)
    return linear


def mat3_to_quat(rotation: np.ndarray) -> np.ndarray:
    """Quaternion xyzw from a 3x3 rotation."""
    m = np.asarray(rotation, dtype=np.float64)
    trace = float(m[0, 0] + m[1, 1] + m[2, 2])
    if trace > 0.0:
        scale = np.sqrt(trace + 1.0) * 2.0
        w = 0.25 * scale
        x = (m[2, 1] - m[1, 2]) / scale
        y = (m[0, 2] - m[2, 0]) / scale
        z = (m[1, 0] - m[0, 1]) / scale
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        scale = np.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2.0
        w = (m[2, 1] - m[1, 2]) / scale
        x = 0.25 * scale
        y = (m[0, 1] + m[1, 0]) / scale
        z = (m[0, 2] + m[2, 0]) / scale
    elif m[1, 1] > m[2, 2]:
        scale = np.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2.0
        w = (m[0, 2] - m[2, 0]) / scale
        x = (m[0, 1] + m[1, 0]) / scale
        y = 0.25 * scale
        z = (m[1, 2] + m[2, 1]) / scale
    else:
        scale = np.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2.0
        w = (m[1, 0] - m[0, 1]) / scale
        x = (m[0, 2] + m[2, 0]) / scale
        y = (m[1, 2] + m[2, 1]) / scale
        z = 0.25 * scale
    quat = np.array([x, y, z, w], dtype=np.float64)
    return quat / np.linalg.norm(quat)


def quat_to_mat3(quat: Vec3) -> np.ndarray:
    x, y, z, w = (quat / np.linalg.norm(quat)).tolist()
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ],
        dtype=np.float64,
    )


def slerp(start: Vec3, end: Vec3, amount: float) -> np.ndarray:
    """Shortest-path quaternion interpolation. xyzw."""
    a = np.asarray(start, dtype=np.float64)
    b = np.asarray(end, dtype=np.float64)
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    dot = float(np.dot(a, b))
    if dot < 0.0:
        b = -b
        dot = -dot
    if dot > 0.9995:
        mixed = a + (b - a) * amount
        return mixed / np.linalg.norm(mixed)
    theta = float(np.arccos(np.clip(dot, -1.0, 1.0)))
    scale = np.sin(theta)
    return (np.sin((1.0 - amount) * theta) * a + np.sin(amount * theta) * b) / scale


def view_from_quat(quat: Vec3, eye: Vec3) -> np.ndarray:
    """View matrix whose rotation is the interpolated camera orientation."""
    rotation = quat_to_mat3(quat)
    matrix = np.eye(4, dtype=np.float64)
    matrix[:3, :3] = rotation
    matrix[:3, 3] = -rotation @ np.asarray(eye, dtype=np.float64)
    return matrix


def orientation_quat(eye: Vec3, target: Vec3, up: Vec3 = None) -> np.ndarray:
    """World-to-camera quaternion for a look direction."""
    view = look_at(eye, target, np.array([0.0, 1.0, 0.0]) if up is None else up)
    return mat3_to_quat(view[:3, :3])


def _hash_noise(points: np.ndarray, seed: int) -> np.ndarray:
    """Smooth-ish value noise from a seed, one sample per vertex."""
    salted = points * np.array([12.9898, 78.233, 37.719], dtype=np.float64) + seed * 0.173
    waves = np.sin(salted[..., 0] + salted[..., 1] * 1.7 + salted[..., 2] * 0.37)
    coarse = np.sin(points[..., 0] * 3.1 + seed) * np.cos(points[..., 1] * 2.3 - seed) * np.sin(points[..., 2] * 2.7)
    return 0.65 * waves + 0.35 * coarse


def sphere_mesh(stacks: int = 96, slices: int = 192) -> tuple[np.ndarray, np.ndarray]:
    """Unit sphere. Vertices are position, normal, uv. The last column repeats the first."""
    y_index, x_index = np.mgrid[0 : stacks + 1, 0 : slices + 1]
    theta = y_index * np.pi / stacks
    phi = x_index * (2.0 * np.pi) / slices
    # Image north pole is v = 1 after the OpenGL upload flip used by the renderer.
    positions = np.stack(
        (np.sin(theta) * np.cos(phi), np.cos(theta), np.sin(theta) * np.sin(phi)),
        axis=-1,
    ).astype(np.float64)
    u = x_index / slices
    v = 1.0 - (y_index / stacks)
    vertices = np.concatenate((positions, positions, np.stack((u, v), axis=-1)), axis=-1)
    vertices = np.ascontiguousarray(vertices.reshape(-1, 8), dtype=np.float32)
    row = slices + 1
    i0 = (y_index[:-1, :-1] * row + x_index[:-1, :-1]).ravel()
    i1 = i0 + row
    indices = np.stack((i0, i0 + 1, i1, i0 + 1, i1 + 1, i1), axis=-1).ravel()
    return vertices, np.ascontiguousarray(indices, dtype=np.uint32)


def rock_mesh(seed: int) -> tuple[np.ndarray, np.ndarray]:
    """A low irregular rock. Each seed stretches and chips the shape differently."""
    rng = np.random.default_rng(seed)
    stacks = int(rng.integers(6, 9))
    vertices, indices = sphere_mesh(stacks, stacks * 2)
    positions = vertices[:, 0:3].astype(np.float64)
    coarse = _hash_noise(positions, seed)
    fine = _hash_noise(positions * 2.4, seed + 17)
    positions = positions * (1.0 + 0.34 * coarse + 0.12 * fine)[:, None]
    positions *= rng.uniform(0.55, 1.2, size=3)
    chip = rng.normal(size=3)
    chip_length = float(np.linalg.norm(chip))
    if chip_length > 1e-6:
        chip /= chip_length
        dent = np.clip(positions @ chip - float(rng.uniform(0.15, 0.45)), 0.0, 1.0)
        positions -= chip * dent[:, None] * float(rng.uniform(0.25, 0.55))
    vertices = vertices.copy()
    vertices[:, 0:3] = positions.astype(np.float32)
    _recompute_normals(vertices, indices)
    return vertices, indices


def irregular_mesh(stacks: int, slices: int, seed: int, amplitude: float) -> tuple[np.ndarray, np.ndarray]:
    """A lumpy unit rock. Displacement is along the original normal and stays bounded."""
    vertices, indices = sphere_mesh(stacks, slices)
    positions = vertices[:, 0:3].astype(np.float64)
    noise = _hash_noise(positions, seed)
    displaced = positions * (1.0 + amplitude * noise)[:, None]
    vertices = vertices.copy()
    vertices[:, 0:3] = displaced.astype(np.float32)
    _recompute_normals(vertices, indices)
    return vertices, indices


def _recompute_normals(vertices: np.ndarray, indices: np.ndarray) -> None:
    positions = vertices[:, 0:3].astype(np.float64)
    accumulated = np.zeros_like(positions)
    triangles = indices.reshape(-1, 3)
    edges_a = positions[triangles[:, 1]] - positions[triangles[:, 0]]
    edges_b = positions[triangles[:, 2]] - positions[triangles[:, 0]]
    face = np.cross(edges_a, edges_b)
    for corner in range(3):
        np.add.at(accumulated, triangles[:, corner], face)
    lengths = np.linalg.norm(accumulated, axis=1)
    weak = lengths < 1e-8
    lengths[weak] = 1.0
    normals = accumulated / lengths[:, None]
    # Pole vertices shared by a degenerate seam triangle keep the radial direction.
    if np.any(weak):
        radial = positions[weak]
        radial_length = np.linalg.norm(radial, axis=1, keepdims=True)
        radial_length[radial_length < 1e-8] = 1.0
        normals[weak] = radial / radial_length
    vertices[:, 3:6] = normals.astype(np.float32)


def ring_mesh(inner: float, outer: float, segments: int = 256) -> tuple[np.ndarray, np.ndarray]:
    """Flat annulus in the XZ plane, Y up. uv.x runs from inner to outer radius."""
    angles = np.linspace(0.0, 2.0 * np.pi, segments + 1, dtype=np.float64)
    cos = np.cos(angles)
    sin = np.sin(angles)
    inner_pos = np.stack((cos * inner, np.zeros_like(cos), sin * inner), axis=-1)
    outer_pos = np.stack((cos * outer, np.zeros_like(cos), sin * outer), axis=-1)
    normal = np.zeros((segments + 1, 3), dtype=np.float64)
    normal[:, 1] = 1.0
    inner_uv = np.stack((np.zeros(segments + 1), angles / (2.0 * np.pi)), axis=-1)
    outer_uv = np.stack((np.ones(segments + 1), angles / (2.0 * np.pi)), axis=-1)
    inner_v = np.concatenate((inner_pos, normal, inner_uv), axis=-1)
    outer_v = np.concatenate((outer_pos, normal, outer_uv), axis=-1)
    vertices = np.ascontiguousarray(np.concatenate((inner_v, outer_v), axis=0), dtype=np.float32)
    i0 = np.arange(segments, dtype=np.uint32)
    i1 = i0 + (segments + 1)
    indices = np.stack((i0, i0 + 1, i1, i0 + 1, i1 + 1, i1), axis=-1).ravel()
    return vertices, np.ascontiguousarray(indices, dtype=np.uint32)


def extract_planes(clip: np.ndarray) -> np.ndarray:
    """Six frustum planes (normal xyz, distance) from a clip matrix. Normals face inward."""
    # M @ v is the clip vector, so the six planes come from the rows of M.
    matrix = np.asarray(clip, dtype=np.float64)
    combined = (
        matrix[3] + matrix[0],
        matrix[3] - matrix[0],
        matrix[3] + matrix[1],
        matrix[3] - matrix[1],
        matrix[3] + matrix[2],
        matrix[3] - matrix[2],
    )
    planes = np.stack(combined).astype(np.float64)
    lengths = np.linalg.norm(planes[:, :3], axis=1)
    lengths[lengths < 1e-8] = 1.0
    planes /= lengths[:, None]
    return planes


def sphere_in_frustum(planes: np.ndarray, center: Vec3, radius: float) -> bool:
    """True when a sphere may touch the frustum. Outside means every point is out."""
    point = np.asarray(center, dtype=np.float64)
    distance = planes[:, :3] @ point + planes[:, 3]
    return bool(np.all(distance >= -radius))
