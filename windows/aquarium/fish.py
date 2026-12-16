"""Fish that swim horizontally across the aquarium."""

import math
import random
from pathlib import Path

import pygame

SHEET_PATH = Path(__file__).resolve().parent / "assets" / "yellow_tang_swim.png"
BASE_WIDTH = 124
FRAME_COUNT = 6
ANIMATION_FPS = 8
CROP_MIN_ALPHA = 16
PUPIL_MAX_LUMA = 40
MIN_FRAME_SIZE = 32

_phase_random = random.Random()


class Fish:
    """An animated yellow tang that swims and wraps horizontally."""

    _source_frames: tuple[pygame.Surface, ...] | None = None

    def __init__(
        self,
        position: pygame.Vector2,
        velocity: pygame.Vector2,
        screen_width: int,
        scale: float = 1.0,
        animation_time: float | None = None,
    ) -> None:
        """Create a fish at position moving by velocity, in pixels per second.

        scale multiplies the frame width. Height follows the shared frame's
        aspect ratio. Frames face left unless the fish swims right.
        """
        self.position = pygame.Vector2(position)
        self.velocity = pygame.Vector2(velocity)
        self.screen_width = screen_width
        self.scale = scale
        self.frames = self._scaled_frames(scale, faces_left=velocity.x < 0)
        if animation_time is None:
            animation_time = _phase_random.uniform(0, self._loop_duration())
        self.animation_time = animation_time
        self.frame_index = self._frame_index_at(animation_time)

    @staticmethod
    def _loop_duration() -> float:
        """Return the length of one swim cycle in seconds."""
        return FRAME_COUNT / ANIMATION_FPS

    @classmethod
    def _frame_index_at(cls, animation_time: float) -> int:
        """Return the looping frame for an animation clock in seconds."""
        elapsed = animation_time % cls._loop_duration()
        return int(elapsed * ANIMATION_FPS) % FRAME_COUNT

    @classmethod
    def load_frames(cls) -> tuple[pygame.Surface, ...]:
        """Load, split, and align the shared swim frames, once per process."""
        if cls._source_frames is None:
            sheet = pygame.image.load(SHEET_PATH).convert_alpha()
            cls._source_frames = _extract_frames(sheet)
        return cls._source_frames

    @classmethod
    def _scaled_frames(cls, scale: float, faces_left: bool) -> tuple[pygame.Surface, ...]:
        """Scale every shared frame once, flipping copies that swim right."""
        source_frames = cls.load_frames()
        source_width, source_height = source_frames[0].get_size()
        width = round(BASE_WIDTH * scale)
        height = round(width * source_height / source_width)
        scaled = tuple(
            pygame.transform.smoothscale(frame, (width, height)) for frame in source_frames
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


def _extract_frames(sheet: pygame.Surface) -> tuple[pygame.Surface, ...]:
    """Cut out the six fish and pin each one to the same pupil position."""
    mask = pygame.mask.from_surface(sheet, threshold=CROP_MIN_ALPHA)
    rects = [
        rect
        for rect in mask.get_bounding_rects()
        if rect.w >= MIN_FRAME_SIZE and rect.h >= MIN_FRAME_SIZE
    ]
    rects.sort(key=lambda rect: rect.x)
    if len(rects) != FRAME_COUNT:
        raise RuntimeError(f"Expected {FRAME_COUNT} swim frames, found {len(rects)}.")
    pupils = [_pupil_center(sheet, rect) for rect in rects]
    return _align_frames(sheet, rects, pupils)


def _pupil_center(sheet: pygame.Surface, rect: pygame.Rect) -> tuple[float, float]:
    """Return the center of the dark pupil inside one fish."""
    total_x = 0.0
    total_y = 0.0
    count = 0
    for y in range(rect.top, rect.bottom):
        for x in range(rect.left, rect.right):
            color = sheet.get_at((x, y))
            if color.a < CROP_MIN_ALPHA or color.r + color.g + color.b > PUPIL_MAX_LUMA:
                continue
            total_x += x
            total_y += y
            count += 1
    if count == 0:
        return float(rect.centerx), float(rect.centery)
    return total_x / count, total_y / count


def _align_frames(
    sheet: pygame.Surface,
    rects: list[pygame.Rect],
    pupils: list[tuple[float, float]],
) -> tuple[pygame.Surface, ...]:
    """Blit every fish into one canvas with its pupil on the same pixel."""
    left = max(pupil_x - rect.x for (pupil_x, _), rect in zip(pupils, rects))
    right = max(rect.right - pupil_x for (pupil_x, _), rect in zip(pupils, rects))
    top = max(pupil_y - rect.y for (_, pupil_y), rect in zip(pupils, rects))
    bottom = max(rect.bottom - pupil_y for (_, pupil_y), rect in zip(pupils, rects))
    padding = 1
    width = math.ceil(left + right) + padding * 2
    height = math.ceil(top + bottom) + padding * 2
    anchor_x = left + padding
    anchor_y = top + padding

    frames: list[pygame.Surface] = []
    for rect, (pupil_x, pupil_y) in zip(rects, pupils):
        frame = pygame.Surface((width, height), pygame.SRCALPHA)
        destination = (
            round(anchor_x - (pupil_x - rect.x)),
            round(anchor_y - (pupil_y - rect.y)),
        )
        frame.blit(sheet, destination, rect)
        frames.append(frame)
    return tuple(frames)
