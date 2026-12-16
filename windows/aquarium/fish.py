"""Fish that steer through the aquarium.

The combined displays are the viewer's field of view. Fish swim past the
outer left, right, and upper edges, wait out of sight, and come back on a
new course. Seams and gaps between monitors are open water. The sand on
each monitor is the solid boundary.
"""

import math
import random

import pygame

from layout import Water
from scenery import Scenery
from species import FishSpecies

CROP_MIN_ALPHA = 16
BACKGROUND_LAYER = 0
MIDDLE_LAYER = 1
FOREGROUND_LAYER = 2
LAYER_SIZE = (0.62, 0.88, 1.12)
LAYER_SPEED = (0.70, 0.92, 1.08)
LAYER_BRIGHTNESS = (0.58, 0.80, 1.0)
TILT_STEP_DEGREES = 3
STEER_STEP = 1 / 30

_phase_random = random.Random()
_startup_span: float | None = None
_reef_size_cache: tuple[int, int] | None = None


class Fish:
    """An animated fish that steers toward its own destinations."""

    _source_frames: dict[FishSpecies, tuple[pygame.Surface, ...]] = {}

    def __init__(
        self,
        species: FishSpecies,
        position: pygame.Vector2,
        velocity: pygame.Vector2,
        screen_width: int,
        screen_height: int,
        scale: float = 1.0,
        layer: int = MIDDLE_LAYER,
        animation_time: float | None = None,
        water: Water | None = None,
    ) -> None:
        """Create a fish at position moving by velocity, in pixels per second.

        scale multiplies the species base width. Height follows the shared
        frame's aspect ratio. Frames face left unless the fish swims right.
        layer is the depth band: distant fish are smaller, slower, and dimmer.
        water is the combined display area. A single screen is used when it
        is omitted.
        """
        self.species = species
        self.position = pygame.Vector2(position)
        self.velocity = pygame.Vector2(velocity)
        self.water = water or Water.single(screen_width, screen_height)
        self.screen_width = self.water.width
        self.screen_height = self.water.height
        self.scale = scale
        self.layer = layer
        self.brightness = LAYER_BRIGHTNESS[layer]
        self.direction = 1 if velocity.x >= 0 else -1
        self.heading = math.atan2(velocity.y, velocity.x) if velocity.length_squared() else (
            0.0 if self.direction > 0 else math.pi
        )
        self._directed_frames = {
            -1: self._scaled_frames(scale, faces_left=True),
            1: self._scaled_frames(scale, faces_left=False),
        }
        self.frames = self._directed_frames[self.direction]
        self._rotation_cache: dict[tuple[int, int], tuple[pygame.Surface, ...]] = {}
        if animation_time is None:
            animation_time = _phase_random.uniform(0, self._loop_duration())
        self.animation_time = animation_time
        self.frame_index = self._frame_index_at(animation_time)
        self._configure_swim()

    def _loop_duration(self) -> float:
        """Return the length of one swim cycle in seconds."""
        return self.species.frame_count / self.species.animation_fps

    def _frame_index_at(self, animation_time: float) -> int:
        """Return the looping frame for an animation clock in seconds."""
        elapsed = animation_time % self._loop_duration()
        return int(elapsed * self.species.animation_fps) % self.species.frame_count

    @classmethod
    def load_frames(cls, species: FishSpecies) -> tuple[pygame.Surface, ...]:
        """Load and slice one species' swim frames, once per species."""
        cached = cls._source_frames.get(species)
        if cached is None:
            sheet = pygame.image.load(species.sheet_path).convert_alpha()
            _validate_sheet(sheet, species)
            cached = _extract_frames(sheet, species.frame_count)
            cls._source_frames[species] = cached
        return cached

    def _scaled_frames(self, scale: float, faces_left: bool) -> tuple[pygame.Surface, ...]:
        """Scale every shared frame once, flipping copies that swim right."""
        source_frames = self.load_frames(self.species)
        source_width, source_height = source_frames[0].get_size()
        width = max(1, round(self.species.base_width * scale))
        height = max(1, round(width * source_height / source_width))
        scaled = tuple(
            _dim(pygame.transform.smoothscale(frame, (width, height)), self.brightness)
            for frame in source_frames
        )
        if faces_left:
            return scaled
        return tuple(pygame.transform.flip(frame, True, False) for frame in scaled)

    def update(self, dt: float, others: list["Fish"] | None = None) -> None:
        """Steer for dt seconds and advance the swim cycle."""
        if dt <= 0:
            return
        self.animation_time += dt
        self.frame_index = self._frame_index_at(self.animation_time)
        if self.offscreen_time > 0:
            self.offscreen_time -= dt
            if self.offscreen_time > 0:
                return
            dt = -self.offscreen_time
            self.offscreen_time = 0.0
            self._place_at_entry()
        remaining = min(dt, 1.0)
        while remaining > 1e-6 and self.offscreen_time <= 0:
            step = min(remaining, STEER_STEP)
            self._steer(step, others or ())
            remaining -= step

    def _configure_swim(self) -> None:
        """Choose a preferred speed, a turn rate, and the first destination."""
        motion = self.species.motion
        self.cruise_speed = max(1.0, abs(self.velocity.x))
        self.offscreen_time = 0.0
        self._exit_edge: str | None = None
        self.turn_rate = _phase_random.uniform(0.45, 0.75)
        self.acceleration = self.cruise_speed * 0.85
        self.arrival = max(24.0, self._sprite_width() * 0.65)
        self.separation = 1.0
        if motion == "hover":
            self.cruise_speed *= 0.55
            self.turn_rate = _phase_random.uniform(0.7, 1.05)
            self.acceleration = self.cruise_speed * 0.5
            self.arrival = max(18.0, self._sprite_height() * 0.7)
            self.separation = 0.35
        elif motion == "glide":
            self.turn_rate = _phase_random.uniform(0.22, 0.38)
            self.acceleration = self.cruise_speed * 0.45
            self.arrival = self._sprite_width() * 0.9
            self.separation = 0.4
        elif motion == "patrol":
            self.turn_rate = _phase_random.uniform(0.12, 0.22)
            self.acceleration = self.cruise_speed * 0.35
            self.arrival = self._sprite_width()
            self.separation = 0.12
        elif motion == "curve":
            self.turn_rate = _phase_random.uniform(0.32, 0.5)
        min_y, max_y = self._habitat()
        if motion in {"hover", "glide", "patrol"}:
            self.position.y = min(max(self.position.y, min_y), max_y)
        else:
            self.position.y = min(self.position.y, self._floor_y())
        self._has_entered = False
        self.offscreen_time = _startup_delay()
        self._park_offscreen()
        self.velocity.xy = (0, 0)
        self.target = pygame.Vector2(self.position)

    def _steer(self, dt: float, others: list["Fish"]) -> None:
        """Ease heading and speed toward the current destination."""
        if (
            not self._target_is_exit()
            and self.position.distance_to(self.target) < self.arrival * _retarget_fraction(self.species.motion)
        ):
            self._pick_target()
        desired_heading = self._desired_heading(others)
        turn = _wrap_angle(desired_heading - self.heading)
        limit = self.turn_rate * dt
        self.heading += max(-limit, min(limit, turn))
        self.heading = _wrap_angle(self.heading)
        self._update_facing()

        desired_speed = self._desired_speed()
        speed = self.velocity.length()
        speed_step = self.acceleration * dt
        speed += max(-speed_step, min(speed_step, desired_speed - speed))
        speed = max(0.0, speed)
        self.velocity.update(math.cos(self.heading) * speed, math.sin(self.heading) * speed)
        self.position += self.velocity * dt
        self._respect_bounds()

    def _desired_heading(self, others: list["Fish"]) -> float:
        """Blend the destination with a gentle push away from nearby fish."""
        to_target = self.target - self.position
        if to_target.length_squared() < 1:
            course = self.heading
        else:
            course = math.atan2(to_target.y, to_target.x)
        avoid = self._separation_heading(others)
        if avoid is None:
            return course
        return _mix_angle(course, avoid, 0.32 * self.separation)

    def _separation_heading(self, others: list["Fish"]) -> float | None:
        """Return a heading that eases this fish out of an overlap."""
        push = pygame.Vector2()
        reach = self._body_radius()
        for other in others:
            if other is self or other.offscreen_time > 0 or other.layer != self.layer:
                continue
            offset = self.position - other.position
            distance = offset.length()
            if distance < 1:
                offset = pygame.Vector2(1, 0)
                distance = 1
            limit = reach + other._body_radius()
            if distance < limit:
                push += offset * ((limit - distance) / distance)
        if push.length_squared() < 1:
            return None
        return math.atan2(push.y, push.x)

    def _desired_speed(self) -> float:
        """Slow gently near a destination. Departures and glides keep speed."""
        motion = self.species.motion
        if motion in {"patrol", "glide"} or self._target_is_exit():
            return self.cruise_speed
        distance = self.position.distance_to(self.target)
        if distance >= self.arrival:
            return self.cruise_speed
        fraction = distance / self.arrival
        if motion == "hover":
            return self.cruise_speed * (0.12 + 0.88 * fraction)
        return self.cruise_speed * (0.58 + 0.42 * fraction)

    def _pick_target(self) -> None:
        """Choose a destination, sometimes beyond the view so the fish can leave."""
        motion = self.species.motion
        min_y, max_y = self._habitat()
        forward = 1.0 if math.cos(self.heading) >= 0 else -1.0
        if motion == "patrol":
            rise = self.screen_height * _phase_random.uniform(-0.03, 0.03)
            y = min(max(self.position.y + rise, min_y), max_y)
            self._target_past_side(forward, y)
            return
        if motion == "glide":
            y = self.position.y + self.screen_height * _phase_random.uniform(-0.045, 0.045)
            self._target_past_side(forward, min(max(y, min_y), max_y))
            return
        if motion == "hover":
            if _phase_random.random() < 0.2:
                self._target_past_side(forward, min(max(self.position.y, min_y), max_y))
                return
            distance = _phase_random.uniform(0.45, 1.1) * self._sprite_height()
            horizontal = forward * distance * _phase_random.uniform(0.05, 0.45)
            vertical = distance * _phase_random.uniform(-1.0, 1.0)
            self._place_target(
                self.position.x + horizontal,
                self.position.y + vertical,
                min_y,
                max_y,
                confine=True,
            )
            return
        if _phase_random.random() < (0.55 if motion == "curve" else 0.5):
            self._target_open_exit(forward)
            return
        if _phase_random.random() < (0.18 if motion == "curve" else 0.14):
            forward *= -1
        distance = self.screen_width * _phase_random.uniform(0.22, 0.55)
        rise = distance * math.tan(math.radians(34 if motion == "curve" else 26))
        vertical = _phase_random.uniform(-rise, rise)
        self._place_target(
            self.position.x + forward * distance,
            self.position.y + vertical,
            min_y,
            max_y,
            confine=False,
        )

    def _place_target(
        self,
        x: float,
        y: float,
        min_y: float,
        max_y: float,
        confine: bool,
    ) -> None:
        """Store a destination, keeping confined species inside their band."""
        if confine:
            y = min(max(y, min_y), max_y)
        else:
            y = min(y, self._floor_y())
        if abs(x - self.position.x) < 8 and abs(y - self.position.y) < 8:
            x = self.position.x + math.copysign(self.screen_width * 0.3, math.cos(self.heading) or 1)
        self.target.update(x, y)

    def _target_past_side(self, forward: float, y: float) -> None:
        """Aim beyond the side the fish is already facing."""
        extra = self._sprite_width() * _phase_random.uniform(0.55, 1.35)
        x = self.water.right + extra if forward >= 0 else self.water.left - extra
        self.target.update(x, y)

    def _target_open_exit(self, forward: float) -> None:
        """Aim through the top or a side, on a diagonal when the roll allows it."""
        if _phase_random.random() < 0.34:
            x = self.position.x + forward * self.screen_width * _phase_random.uniform(0.12, 0.5)
            y = -self._sprite_height() * _phase_random.uniform(0.45, 1.25)
            self.target.update(x, y)
            return
        y = self.position.y + self.screen_height * _phase_random.uniform(-0.2, 0.1)
        self._target_past_side(forward, min(y, self._floor_y()))

    def _target_is_exit(self) -> bool:
        """Return whether the destination lies outside the field of view."""
        if self.target.x < self.water.left - 8 or self.target.x > self.water.right + 8:
            return True
        if self.target.y < self.water.top - 8 and self.species.motion in {"cruise", "curve"}:
            return True
        return False

    def _respect_bounds(self) -> None:
        """Hold species in their water, stop at the sand, and notice a departure."""
        min_y, max_y = self._habitat()
        confined = self.species.motion in {"hover", "glide", "patrol"}
        if confined and self.position.y < min_y:
            self.position.y = min_y
            self.target.y = max(self.target.y, min_y + (max_y - min_y) * 0.35)
        floor = max_y if confined else self._floor_y()
        if self.position.y > floor:
            self.position.y = floor
            self.target.y = min(self.target.y, floor - max(16.0, (floor - min_y) * 0.2))
        if self._touches_view():
            self._has_entered = True
        edge = self._outside_edge()
        if edge is None or not self._has_entered or (edge == "top" and confined):
            return
        self._exit_edge = edge
        self.offscreen_time = self._away_duration()
        self.velocity.xy = (0, 0)

    def _touches_view(self) -> bool:
        """Return whether any part of the sprite is inside the combined displays."""
        half_w = self._sprite_width() / 2
        half_h = self._sprite_height() / 2
        return self.water.touches(self.position.x, self.position.y, half_w, half_h)

    def _outside_edge(self) -> str | None:
        """Return the outer edge this fish has completely crossed, if any."""
        half_w = self._sprite_width() / 2
        half_h = self._sprite_height() / 2
        return self.water.outside_edge(
            self.position.x,
            self.position.y,
            half_w,
            half_h,
            math.cos(self.heading),
            math.sin(self.heading),
        )

    def _away_duration(self) -> float:
        """Return how long this fish stays outside the view."""
        motion = self.species.motion
        if motion == "patrol":
            return _phase_random.uniform(40.0, 70.0)
        if motion == "hover":
            return _phase_random.uniform(5.0, 12.0)
        if motion == "glide":
            return _phase_random.uniform(6.0, 14.0)
        return _phase_random.uniform(3.0, 8.0)

    def _entry_edges(self) -> tuple[str, ...]:
        """Return edges this species may reappear from, skipping the one it left by."""
        if self.species.motion in {"hover", "glide", "patrol"}:
            edges = ["left", "right"]
        else:
            edges = ["left", "right", "top"]
        if self._exit_edge in edges and len(edges) > 1:
            edges = [edge for edge in edges if edge != self._exit_edge]
        return tuple(edges)

    def _entry_pitch(self) -> float:
        """Return how steep a side entrance may be, in radians."""
        motion = self.species.motion
        if motion == "patrol":
            return math.radians(5)
        if motion == "glide":
            return math.radians(8)
        if motion == "hover":
            return math.radians(18)
        if motion == "curve":
            return math.radians(34)
        return math.radians(28)

    def _update_facing(self) -> None:
        """Swap the mirrored sprite as the nose passes vertical.

        The swap waits a few degrees past straight up or down, where both
        mirrorings already point the same way, so the fish never travels
        tail-first.
        """
        forward = math.cos(self.heading)
        if self.direction > 0 and forward < -0.05:
            self.direction = -1
        elif self.direction < 0 and forward > 0.05:
            self.direction = 1
        self.frames = self._directed_frames[self.direction]

    def _tilt_limit(self) -> float:
        """Return how far this species may pitch, in radians.

        Open-water fish can climb and dive. The seahorse stays upright, and
        the ray and shark keep the shallow pitch of their glide and patrol.
        """
        motion = self.species.motion
        if motion == "hover":
            return math.radians(8)
        if motion == "glide":
            return math.radians(14)
        if motion == "patrol":
            return math.radians(12)
        return math.radians(90)

    def _visual_tilt(self) -> float:
        """Return the screen-clockwise pitch from this sprite's level pose."""
        if self.direction > 0:
            tilt = self.heading
        else:
            tilt = _wrap_angle(self.heading - math.pi)
        limit = self._tilt_limit()
        return max(-limit, min(limit, tilt))

    def _rotated_frames(self) -> tuple[pygame.Surface, ...]:
        """Return frames for the current tilt, rotating a bucket only once."""
        limit = int(round(math.degrees(self._tilt_limit()) / TILT_STEP_DEGREES))
        bucket = int(round(math.degrees(self._visual_tilt()) / TILT_STEP_DEGREES))
        bucket = max(-limit, min(limit, bucket))
        key = (self.direction, bucket)
        cached = self._rotation_cache.get(key)
        if cached is None:
            # Tilt is already clockwise from this facing's rest heading.
            # Pygame's positive angle is counter-clockwise for both mirrorings.
            angle = -bucket * TILT_STEP_DEGREES
            cached = tuple(
                pygame.transform.rotate(frame, angle) for frame in self._directed_frames[self.direction]
            )
            if len(self._rotation_cache) > 36:
                self._rotation_cache.pop(next(iter(self._rotation_cache)))
            self._rotation_cache[key] = cached
        return cached

    def draw(self, surface: pygame.Surface) -> None:
        """Blit the current frame, tilted to follow the swim heading."""
        if self.offscreen_time > 0:
            return
        frame = self._rotated_frames()[self.frame_index]
        destination = frame.get_rect(center=(round(self.position.x), round(self.position.y)))
        surface.blit(frame, destination)

    def _sprite_width(self) -> float:
        return float(self._directed_frames[self.direction][0].get_width())

    def _sprite_height(self) -> float:
        return float(self._directed_frames[self.direction][0].get_height())

    def _horizontal_extent(self) -> float:
        return self._sprite_width() / 2

    def _body_radius(self) -> float:
        return min(self._sprite_width(), self._sprite_height()) * 0.42

    def _floor_y(self) -> float:
        """Return the sand limit of the monitor under this fish."""
        return self.water.floor_at(self.position.x, self.position.y, self._sprite_height(), _reef_size())

    def _habitat(self) -> tuple[float, float]:
        """Return this species' depth band on the monitor under the fish."""
        return self._habitat_in(self.water.region_at(self.position.x, self.position.y))

    def _habitat_in(self, region) -> tuple[float, float]:
        """Return this species' depth band on one monitor."""
        floor = region.floor_y(self._sprite_height(), _reef_size())
        ceiling = region.y + self._sprite_height() * 0.15
        if floor <= ceiling:
            local_floor = floor - region.y
            middle = region.y + min(region.height, local_floor) * 0.5
            return middle, middle
        span = floor - ceiling
        min_y = ceiling + span * self.species.depth_min
        max_y = min(floor, ceiling + span * self.species.depth_max)
        return min_y, max_y

    def _park_offscreen(self) -> None:
        """Hold a fish fully outside the combined displays until its visit begins."""
        margin = self._horizontal_extent() + 4
        if math.cos(self.heading) < 0:
            self.position.x = self.water.left - margin
        else:
            self.position.x = self.water.right + margin
        self.velocity.xy = (0, 0)

    def _place_at_entry(self) -> None:
        """Arrive just outside a random edge, already swimming inward."""
        self._has_entered = False
        edge = _phase_random.choice(self._entry_edges())
        region = _phase_random.choice(self.water.regions_on_edge(edge))
        min_y, max_y = self._habitat_in(region)
        half_w = self._sprite_width() / 2
        half_h = self._sprite_height() / 2
        pitch = self._entry_pitch()
        if edge == "left":
            self.position.update(self.water.left - half_w - 1, _phase_random.uniform(min_y, max_y))
            self.heading = _phase_random.uniform(-pitch, pitch)
        elif edge == "right":
            self.position.update(self.water.right + half_w + 1, _phase_random.uniform(min_y, max_y))
            self.heading = _wrap_angle(math.pi + _phase_random.uniform(-pitch, pitch))
        else:
            inset = half_w + 8
            span_left = region.x + inset
            span_right = region.x + region.width - inset
            self.position.update(
                _phase_random.uniform(span_left, max(span_left, span_right)),
                region.y - half_h - 1,
            )
            slant = _phase_random.uniform(math.radians(24), math.radians(52))
            self.heading = math.pi / 2 + slant * _phase_random.choice((-1.0, 1.0))
        self._set_course_ahead()
        self.direction = 1 if math.cos(self.heading) >= 0 else -1
        self.frames = self._directed_frames[self.direction]
        self.velocity.update(
            math.cos(self.heading) * self.cruise_speed,
            math.sin(self.heading) * self.cruise_speed,
        )

    def _set_course_ahead(self) -> None:
        """Place the first destination along the entry heading."""
        distance = math.hypot(self.screen_width, self.screen_height) * _phase_random.uniform(0.5, 1.05)
        x = self.position.x + math.cos(self.heading) * distance
        y = self.position.y + math.sin(self.heading) * distance
        min_y, max_y = self._habitat()
        motion = self.species.motion
        if motion == "hover":
            y = min(max(self.position.y + math.sin(self.heading) * self._sprite_height(), min_y), max_y)
            reach = self._sprite_height() * _phase_random.uniform(1.4, 3.2)
            x = self.position.x + math.copysign(reach, math.cos(self.heading) or 1)
            margin = self._sprite_width()
            x = min(max(x, self.water.left + margin), self.water.right - margin)
        elif motion in {"glide", "patrol"}:
            y = min(max(y, min_y), max_y)
            if math.cos(self.heading) >= 0:
                x = max(x, self.water.right + self._sprite_width() * 0.4)
            else:
                x = min(x, self.water.left - self._sprite_width() * 0.4)
        else:
            y = min(y, self._floor_y())
        self.target.update(x, y)


def _reef_size() -> tuple[int, int]:
    """Return the reef picture size, loaded once the display can convert it."""
    global _reef_size_cache
    if _reef_size_cache is None:
        _reef_size_cache = Scenery.load_source().get_size()
    return _reef_size_cache


def _startup_delay() -> float:
    """Return when this fish first enters, spread across the opening half-minute."""
    global _startup_span
    if _startup_span is None:
        _startup_span = _phase_random.uniform(30.0, 45.0)
    return _phase_random.uniform(1.0, _startup_span)


def _retarget_fraction(motion: str) -> float:
    """How close a fish gets before it chooses another destination."""
    if motion == "hover":
        return 0.22
    if motion == "patrol":
        return 0.85
    if motion == "glide":
        return 0.4
    return 0.55


def _wrap_angle(angle: float) -> float:
    """Wrap an angle into the range -pi to pi."""
    return (angle + math.pi) % math.tau - math.pi


def _mix_angle(start: float, end: float, weight: float) -> float:
    """Move from start toward end by weight, without crossing the long way."""
    return _wrap_angle(start + _wrap_angle(end - start) * weight)


def _dim(frame: pygame.Surface, brightness: float) -> pygame.Surface:
    """Darken a frame once. Full brightness returns the same surface."""
    if brightness >= 0.995:
        return frame
    image = frame.copy()
    shade = pygame.Surface(frame.get_size(), pygame.SRCALPHA)
    level = max(0, min(255, round(brightness * 255)))
    shade.fill((level, level, level, 255))
    image.blit(shade, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return image


def _validate_sheet(sheet: pygame.Surface, species: FishSpecies) -> None:
    """Require the sheet width to divide evenly into the species frame count."""
    width, height = sheet.get_size()
    if height < 1 or width < species.frame_count or width % species.frame_count != 0:
        raise ValueError(
            f"{species.name} sprite sheet is {width}x{height} pixels; "
            f"width must divide evenly into {species.frame_count} frames."
        )


def _extract_frames(sheet: pygame.Surface, frame_count: int) -> tuple[pygame.Surface, ...]:
    """Slice the sheet into equal columns and trim one shared transparent margin."""
    frame_width = sheet.get_width() // frame_count
    frame_height = sheet.get_height()
    cells = []
    for index in range(frame_count):
        rect = pygame.Rect(index * frame_width, 0, frame_width, frame_height)
        cell = pygame.Surface((frame_width, frame_height), pygame.SRCALPHA)
        cell.blit(sheet, (0, 0), rect)
        cells.append(cell)
    crop = _shared_margin(cells)
    return tuple(cell.subsurface(crop).copy() for cell in cells)


def _shared_margin(frames: list[pygame.Surface]) -> pygame.Rect:
    """Return one crop rect that covers every frame's opaque pixels."""
    bounds = [frame.get_bounding_rect(min_alpha=CROP_MIN_ALPHA) for frame in frames]
    left = min(rect.left for rect in bounds)
    top = min(rect.top for rect in bounds)
    right = max(rect.right for rect in bounds)
    bottom = max(rect.bottom for rect in bounds)
    return pygame.Rect(left, top, right - left, bottom - top)
