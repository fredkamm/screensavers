"""Fish that swim across the aquarium."""

import math
import random

import pygame

from species import FishSpecies

CROP_MIN_ALPHA = 16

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
        self.frames = self._scaled_frames(scale, faces_left=velocity.x < 0)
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
        previous = self.swim_time
        self.swim_time += dt
        self.position.x += self.direction * self._horizontal_distance(previous, self.swim_time)
        self._wrap_horizontally()
        self.position.y = self._vertical_position()
        self.velocity.update(
            self.direction * self._horizontal_speed(),
            self._vertical_velocity(),
        )
        self.animation_time += dt
        self.frame_index = self._frame_index_at(self.animation_time)

    def _configure_swim(self) -> None:
        """Choose a private bob and a slow speed pulse that stays in range."""
        self.direction = 1 if self.velocity.x >= 0 else -1
        self.cruise_speed = abs(self.velocity.x)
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

    def _vertical_limits(self) -> tuple[float, float]:
        """Return the center y range that keeps the sprite fully on screen."""
        half_height = max(frame.get_height() for frame in self.frames) / 2
        if self.screen_height <= half_height * 2:
            middle = self.screen_height / 2
            return middle, middle
        return half_height, self.screen_height - half_height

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

    def _horizontal_distance(self, start: float, end: float) -> float:
        """Return pixels traveled from start to end at the eased cruising speed."""
        elapsed = end - start
        omega = self.speed_frequency
        if omega == 0:
            return self.cruise_speed * elapsed
        return self.cruise_speed * elapsed + self.speed_variation / omega * (
            math.cos(self.speed_phase + omega * start)
            - math.cos(self.speed_phase + omega * end)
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
        if self.position.x - extent > self.screen_width:
            self.position.x = -extent
        elif self.position.x + extent < 0:
            self.position.x = self.screen_width + extent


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
