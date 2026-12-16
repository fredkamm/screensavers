"""Fish that swim horizontally across the aquarium."""

from pathlib import Path

import pygame

SPRITE_PATH = Path(__file__).resolve().parent / "assets" / "yellow_tang.png"
BASE_WIDTH = 124
CROP_MIN_ALPHA = 16


class Fish:
    """A yellow tang that moves with its own velocity and wraps horizontally."""

    _source_sprite: pygame.Surface | None = None

    def __init__(
        self,
        position: pygame.Vector2,
        velocity: pygame.Vector2,
        screen_width: int,
        scale: float = 1.0,
    ) -> None:
        """Create a fish at position moving by velocity, in pixels per second.

        scale multiplies the sprite width. Height follows the cropped image's
        aspect ratio. The original sprite faces left.
        """
        self.position = pygame.Vector2(position)
        self.velocity = pygame.Vector2(velocity)
        self.screen_width = screen_width
        self.scale = scale
        self.image = self._scaled_sprite(scale, faces_left=velocity.x < 0)

    @classmethod
    def load_sprite(cls) -> pygame.Surface:
        """Load and crop the shared yellow tang, once per process."""
        if cls._source_sprite is None:
            image = pygame.image.load(SPRITE_PATH).convert_alpha()
            bounds = image.get_bounding_rect(min_alpha=CROP_MIN_ALPHA)
            cls._source_sprite = image.subsurface(bounds).copy()
        return cls._source_sprite

    @classmethod
    def _scaled_sprite(cls, scale: float, faces_left: bool) -> pygame.Surface:
        """Return a cached-size sprite, flipped when the fish swims right."""
        source = cls.load_sprite()
        width = round(BASE_WIDTH * scale)
        height = round(width * source.get_height() / source.get_width())
        scaled = pygame.transform.smoothscale(source, (width, height))
        if faces_left:
            return scaled
        return pygame.transform.flip(scaled, True, False)

    def update(self, dt: float) -> None:
        """Move velocity * dt seconds, then wrap past either horizontal edge."""
        self.position += self.velocity * dt
        self._wrap_horizontally()

    def draw(self, surface: pygame.Surface) -> None:
        """Blit the cached sprite centered on the fish position."""
        destination = self.image.get_rect(
            center=(round(self.position.x), round(self.position.y))
        )
        surface.blit(self.image, destination)

    def _horizontal_extent(self) -> float:
        """Return half the sprite width, the distance from center to either edge."""
        return self.image.get_width() / 2

    def _wrap_horizontally(self) -> None:
        """Place the fish just off the opposite edge once it has fully exited."""
        extent = self._horizontal_extent()
        if self.position.x - extent > self.screen_width:
            self.position.x = -extent
        elif self.position.x + extent < 0:
            self.position.x = self.screen_width + extent
