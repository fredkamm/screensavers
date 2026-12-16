"""Fish that swim across the aquarium."""

import math
import random

import pygame

from species import FishSpecies

CROP_MIN_ALPHA = 16
MIN_TURN_INTERVAL = 12.0
MAX_TURN_INTERVAL = 30.0
MIN_TURN_DURATION = 1.8
MAX_TURN_DURATION = 3.2
CRUISING = "cruising"
DECELERATING = "decelerating"
ACCELERATING = "accelerating"

_phase_random = random.Random()


class Fish:
    """An animated fish that drifts vertically and wraps horizontally."""

    _source_frames: dict[FishSpecies, tuple[pygame.Surface, ...]] = {}

    def __init__(
        self,
        species: FishSpecies,
        position: pygame.Vector2,
        velocity: pygame.Vector2,
        screen_width: int,
        screen_height: int,
        scale: float = 1.0,
        animation_time: float | None = None,
    ) -> None:
        """Create a fish at position moving by velocity, in pixels per second.

        scale multiplies the species base width. Height follows the shared
        frame's aspect ratio. Frames face left unless the fish swims right.
        screen_height keeps the vertical drift on screen.
        """
        self.species = species
        self.position = pygame.Vector2(position)
        self.velocity = pygame.Vector2(velocity)
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.scale = scale
        self.direction = 1 if velocity.x >= 0 else -1
        self._directed_frames = {
            -1: self._scaled_frames(scale, faces_left=True),
            1: self._scaled_frames(scale, faces_left=False),
        }
        self.frames = self._directed_frames[self.direction]
        if animation_time is None:
            animation_time = _phase_random.uniform(0, self._loop_duration())
        self.animation_time = animation_time
        self.frame_index = self._frame_index_at(animation_time)
        self.swim_time = 0.0
        self._configure_swim()
        self.position.y = self._vertical_position()
        self.velocity.update(
            self.direction * self._horizontal_speed(),
            self._vertical_velocity(),
        )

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
        width = round(self.species.base_width * scale)
        height = round(width * source_height / source_width)
        scaled = tuple(
            pygame.transform.smoothscale(frame, (width, height))
            for frame in source_frames
        )
        if faces_left:
            return scaled
        return tuple(pygame.transform.flip(frame, True, False) for frame in scaled)

    def update(self, dt: float) -> None:
        """Move for dt seconds, wrap horizontally, and advance the swim cycle."""
        if self.offscreen_time > 0:
            self.offscreen_time -= dt
            if self.offscreen_time > 0:
                self.animation_time += dt
                self.frame_index = self._frame_index_at(self.animation_time)
                return
            dt = -self.offscreen_time
            self.offscreen_time = 0
            self._place_at_entry()
        previous = self.swim_time
        self.swim_time += dt
        self._advance_horizontal(previous, self.swim_time)
        self._wrap_horizontally()
        self.position.y = self._vertical_position()
        self.velocity.update(
            self.direction * self._horizontal_speed() * self._turn_factor(),
            self._vertical_velocity(),
        )
        self.animation_time += dt
        self.frame_index = self._frame_index_at(self.animation_time)

    def _configure_swim(self) -> None:
        """Choose a private bob, a slow speed pulse, and a turn timer."""
        self.cruise_speed = abs(self.velocity.x)
        self.offscreen_time = 0.0
        self.away_time = 0.0
        self.turn_state = CRUISING
        self.turn_elapsed = 0.0
        self.turn_duration = _phase_random.uniform(MIN_TURN_DURATION, MAX_TURN_DURATION)
        self.time_until_turn = _phase_random.uniform(MIN_TURN_INTERVAL, MAX_TURN_INTERVAL)
        available = min(
            self.cruise_speed - self.species.min_speed,
            self.species.max_speed - self.cruise_speed,
        )
        self.speed_variation = max(0.0, min(available, self.cruise_speed * 0.12))
        self.speed_frequency = _phase_random.uniform(0.16, 0.38)
        self.speed_phase = _phase_random.uniform(0, math.tau)

        min_y, max_y = self._vertical_limits()
        room = max(0.0, min(self.position.y - min_y, max_y - self.position.y))
        desired = self.frames[0].get_height() * _phase_random.uniform(0.1, 0.28)
        amplitude = min(desired, room)
        share = _phase_random.uniform(0.35, 0.65)
        self.bob_amplitudes = (amplitude * share, amplitude * (1.0 - share))
        self.bob_frequencies = (
            _phase_random.uniform(0.28, 0.52),
            _phase_random.uniform(0.11, 0.22),
        )
        self.bob_phases = (
            _phase_random.uniform(0, math.tau),
            _phase_random.uniform(0, math.tau),
        )
        offset = self._vertical_offset(0.0)
        low = min_y + amplitude
        high = max_y - amplitude
        if low > high:
            self.bob_amplitudes = (0.0, 0.0)
            self.rest_y = (min_y + max_y) / 2
        else:
            self.rest_y = min(max(self.position.y - offset, low), high)
        self._apply_motion()

    def _apply_motion(self) -> None:
        """Retune bob and speed for a species without changing the cruise path."""
        motion = self.species.motion
        if motion == "cruise":
            return
        peak = self.cruise_speed
        min_y, max_y = self._vertical_limits()
        room = max(0.0, (max_y - min_y) / 2)
        height = self.frames[0].get_height()
        total = self.bob_amplitudes[0] + self.bob_amplitudes[1]
        share = self.bob_amplitudes[0] / total if total else 0.5
        if motion == "hover":
            self.cruise_speed = peak * 0.55
            self.speed_variation = peak * 0.45
            self.speed_frequency *= 0.5
            amplitude = min(height * 0.9, room)
            frequency_scale = 0.55
            self.time_until_turn *= 1.6
        elif motion == "glide":
            self.speed_variation = min(self.speed_variation, peak * 0.05)
            self.speed_frequency *= 0.65
            amplitude = min(max(height * 0.8, (max_y - min_y) * 0.28), room)
            frequency_scale = 0.35
            self.time_until_turn *= 1.5
            self.turn_duration *= 1.25
        elif motion == "patrol":
            self.speed_variation = min(self.speed_variation, peak * 0.04)
            amplitude = min(height * 0.045, room)
            frequency_scale = 0.45
            self.time_until_turn = math.inf
            self.away_time = 45.0 + (self.speed_phase / math.tau) * 45.0
            self.offscreen_time = 8.0 + (self.bob_phases[1] / math.tau) * 40.0
        else:
            self.speed_variation = min(self.speed_variation, peak * 0.08)
            self.speed_frequency *= 0.75
            amplitude = min(height * 0.55, room)
            frequency_scale = 0.5
        self.bob_frequencies = (
            self.bob_frequencies[0] * frequency_scale,
            self.bob_frequencies[1] * frequency_scale,
        )
        self.bob_amplitudes = (amplitude * share, amplitude * (1.0 - share))
        offset = self._vertical_offset(0.0)
        low = min_y + amplitude
        high = max_y - amplitude
        if low > high:
            self.bob_amplitudes = (0.0, 0.0)
            self.rest_y = (min_y + max_y) / 2
        else:
            self.rest_y = min(max(self.position.y - offset, low), high)
        if motion == "patrol":
            self._park_offscreen()

    def _vertical_limits(self) -> tuple[float, float]:
        """Return the center y range that keeps the sprite fully on screen."""
        half_height = max(frame.get_height() for frame in self.frames) / 2
        if self.screen_height <= half_height * 2:
            middle = self.screen_height / 2
            return middle, middle
        full_min = half_height
        full_max = self.screen_height - half_height
        span = full_max - full_min
        min_y = full_min + span * self.species.depth_min
        max_y = full_min + span * self.species.depth_max
        if min_y > max_y:
            middle = (full_min + full_max) / 2
            return middle, middle
        return min_y, max_y

    def _vertical_offset(self, time: float) -> float:
        """Return the combined sine drift, in pixels, at time."""
        return (
            self.bob_amplitudes[0]
            * math.sin(self.bob_phases[0] + time * self.bob_frequencies[0])
            + self.bob_amplitudes[1]
            * math.sin(self.bob_phases[1] + time * self.bob_frequencies[1])
        )

    def _vertical_position(self) -> float:
        """Return a bounded center y for the current swim time."""
        min_y, max_y = self._vertical_limits()
        y = self.rest_y + self._vertical_offset(self.swim_time)
        return min(max(y, min_y), max_y)

    def _vertical_velocity(self) -> float:
        """Return the vertical speed, in pixels per second, at the current time."""
        return (
            self.bob_amplitudes[0]
            * self.bob_frequencies[0]
            * math.cos(self.bob_phases[0] + self.swim_time * self.bob_frequencies[0])
            + self.bob_amplitudes[1]
            * self.bob_frequencies[1]
            * math.cos(self.bob_phases[1] + self.swim_time * self.bob_frequencies[1])
        )

    def _horizontal_speed(self) -> float:
        """Return the cruising speed eased by a slow sine, in pixels per second."""
        wave = math.sin(self.speed_phase + self.swim_time * self.speed_frequency)
        return self.cruise_speed + self.speed_variation * wave

    def _turn_factor(self) -> float:
        """Return 1 while cruising, and the ramp progress during a turn."""
        if self.turn_state == CRUISING or self.turn_duration <= 0:
            return 1.0 if self.turn_state == CRUISING else 0.0
        progress = self.turn_elapsed / self.turn_duration
        if self.turn_state == DECELERATING:
            return max(0.0, 1.0 - progress)
        return min(1.0, progress)

    def _advance_horizontal(self, start: float, end: float) -> None:
        """Integrate horizontal motion, including a turn that falls inside the step."""
        time = start
        while end - time > 1e-8:
            state = self.turn_state
            if state == CRUISING:
                step = min(end - time, max(0.0, self.time_until_turn))
                self.position.x += self.direction * self._eased_distance(time, time + step, 1.0, 1.0)
                self.time_until_turn -= step
                time += step
                if self.time_until_turn <= 1e-8:
                    self.turn_state = DECELERATING
                    self.turn_elapsed = 0.0
            elif state == DECELERATING:
                step = min(end - time, max(0.0, self.turn_duration - self.turn_elapsed))
                factor_start = 1.0 - self.turn_elapsed / self.turn_duration
                factor_end = 1.0 - (self.turn_elapsed + step) / self.turn_duration
                self.position.x += self.direction * self._eased_distance(
                    time, time + step, factor_start, factor_end
                )
                self.turn_elapsed += step
                time += step
                if self.turn_duration - self.turn_elapsed <= 1e-8:
                    self.direction *= -1
                    self.frames = self._directed_frames[self.direction]
                    self.turn_state = ACCELERATING
                    self.turn_elapsed = 0.0
            else:
                step = min(end - time, max(0.0, self.turn_duration - self.turn_elapsed))
                factor_start = self.turn_elapsed / self.turn_duration
                factor_end = (self.turn_elapsed + step) / self.turn_duration
                self.position.x += self.direction * self._eased_distance(
                    time, time + step, factor_start, factor_end
                )
                self.turn_elapsed += step
                time += step
                if self.turn_duration - self.turn_elapsed <= 1e-8:
                    self.turn_state = CRUISING
                    self.turn_elapsed = 0.0
                    self.time_until_turn = _phase_random.uniform(
                        MIN_TURN_INTERVAL, MAX_TURN_INTERVAL
                    )
            if step <= 1e-8 and self.turn_state == state:
                break

    def _eased_distance(
        self,
        start: float,
        end: float,
        factor_start: float,
        factor_end: float,
    ) -> float:
        """Integrate eased cruising speed times a linear turn factor."""
        elapsed = end - start
        if elapsed == 0:
            return 0.0
        slope = (factor_end - factor_start) / elapsed
        base = self.cruise_speed * (
            factor_start * elapsed + slope * elapsed * elapsed / 2
        )
        omega = self.speed_frequency
        if omega == 0 or self.speed_variation == 0:
            return base
        phi = self.speed_phase + omega * start
        cosine_start = math.cos(phi)
        cosine_end = math.cos(phi + omega * elapsed)
        sine_start = math.sin(phi)
        sine_end = math.sin(phi + omega * elapsed)
        sine_integral = (cosine_start - cosine_end) / omega
        weighted_integral = (
            -elapsed * cosine_end / omega + (sine_end - sine_start) / (omega * omega)
        )
        return base + self.speed_variation * (
            factor_start * sine_integral + slope * weighted_integral
        )

    def draw(self, surface: pygame.Surface) -> None:
        """Blit the current animation frame centered on the fish position."""
        frame = self.frames[self.frame_index]
        destination = frame.get_rect(center=(round(self.position.x), round(self.position.y)))
        surface.blit(frame, destination)

    def _horizontal_extent(self) -> float:
        """Return half of the shared frame width."""
        return self.frames[0].get_width() / 2

    def _wrap_horizontally(self) -> None:
        """Place the fish just off the opposite edge once it has fully exited."""
        extent = self._horizontal_extent()
        exited_right = self.position.x - extent > self.screen_width
        exited_left = self.position.x + extent < 0
        if self.species.motion == "patrol" and (exited_right or exited_left):
            self.offscreen_time = self.away_time
            self._park_offscreen()
            return
        if exited_right:
            self.position.x = -extent
        elif exited_left:
            self.position.x = self.screen_width + extent

    def _park_offscreen(self) -> None:
        """Hold a patrolling fish fully outside the screen."""
        margin = self._horizontal_extent() + 4
        if self.direction < 0:
            self.position.x = -margin
        else:
            self.position.x = self.screen_width + margin

    def _place_at_entry(self) -> None:
        """Start a pass just outside the edge the fish swims in from."""
        extent = self._horizontal_extent()
        if self.direction < 0:
            self.position.x = self.screen_width + extent
        else:
            self.position.x = -extent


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
