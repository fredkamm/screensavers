"""Fish that swim horizontally across the aquarium."""

import random

import pygame

from species import FishSpecies

CROP_MIN_ALPHA = 16

_phase_random = random.Random()


class Fish:
    """An animated fish that swims and wraps horizontally."""

    _source_frames: dict[FishSpecies, tuple[pygame.Surface, ...]] = {}

    def __init__(
        self,
        species: FishSpecies,
        position: pygame.Vector2,
        velocity: pygame.Vector2,
        screen_width: int,
        scale: float = 1.0,
        animation_time: float | None = None,
    ) -> None:
        """Create a fish at position moving by velocity, in pixels per second.

        scale multiplies the species base width. Height follows the shared
        frame's aspect ratio. Frames face left unless the fish swims right.
        """
        self.species = species
        self.position = pygame.Vector2(position)
        self.velocity = pygame.Vector2(velocity)
        self.screen_width = screen_width
        self.scale = scale
        self.frames = self._scaled_frames(scale, faces_left=velocity.x < 0)
        if animation_time is None:
            animation_time = _phase_random.uniform(0, self._loop_duration())
        self.animation_time = animation_time
        self.frame_index = self._frame_index_at(animation_time)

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
        self.position += self.velocity * dt
        self._wrap_horizontally()
        self.animation_time += dt
        self.frame_index = self._frame_index_at(self.animation_time)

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
