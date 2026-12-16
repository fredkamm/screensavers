"""Fullscreen reef background for the aquarium."""

from pathlib import Path

import pygame

REEF_PATH = Path(__file__).resolve().parent / "assets" / "reef_background.png"


class Scenery:
    """A reef picture that fills the screen without stretching."""

    _source: pygame.Surface | None = None

    def __init__(self, screen_width: int, screen_height: int, enabled: bool = True) -> None:
        """Prepare a background for a screen of the given size."""
        self.enabled = enabled
        self.screen_width = screen_width
        self.screen_height = screen_height
        self._scaled: pygame.Surface | None = None

    @classmethod
    def load_source(cls) -> pygame.Surface:
        """Load the reef image, once per process."""
        if cls._source is None:
            cls._source = pygame.image.load(REEF_PATH).convert_alpha()
        return cls._source

    def image(self) -> pygame.Surface:
        """Return the reef scaled to cover the screen, cached after the first use.

        One scale factor is applied to both axes. The picture is large enough
        to cover the display, and the extra edge is cropped by centering.
        """
        if self._scaled is None:
            source = self.load_source()
            scale = max(
                self.screen_width / source.get_width(),
                self.screen_height / source.get_height(),
            )
            width = max(1, round(source.get_width() * scale))
            height = max(1, round(source.get_height() * scale))
            self._scaled = pygame.transform.smoothscale(source, (width, height))
        return self._scaled

    def to_screen(self, across: float, down: float) -> tuple[float, float]:
        """Map a point in the reef picture, from 0 to 1, onto the screen."""
        image = self.image()
        x = (self.screen_width - image.get_width()) / 2 + across * image.get_width()
        y = (self.screen_height - image.get_height()) / 2 + down * image.get_height()
        return x, y

    def draw(self, surface: pygame.Surface) -> None:
        """Blit the cached reef, centered, behind everything else."""
        if not self.enabled:
            return
        image = self.image()
        x = (self.screen_width - image.get_width()) // 2
        y = (self.screen_height - image.get_height()) // 2
        surface.blit(image, (x, y))
