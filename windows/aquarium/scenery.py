"""Bottom reef scenery for the aquarium."""

from pathlib import Path

import pygame

REEF_PATH = Path(__file__).resolve().parent / "assets" / "reef_floor.png"
CROP_MIN_ALPHA = 16


class Scenery:
    """A reef anchored to the bottom of the screen."""

    _source: pygame.Surface | None = None

    def __init__(self, screen_width: int, screen_height: int, enabled: bool = True) -> None:
        """Prepare a reef scaled to screen_width."""
        self.enabled = enabled
        self.screen_width = screen_width
        self.screen_height = screen_height
        self._scaled: pygame.Surface | None = None

    @classmethod
    def load_source(cls) -> pygame.Surface:
        """Load and crop the reef image, once per process."""
        if cls._source is None:
            image = pygame.image.load(REEF_PATH).convert_alpha()
            bounds = image.get_bounding_rect(min_alpha=CROP_MIN_ALPHA)
            if bounds.width > 0 and bounds.height > 0:
                cls._source = image.subsurface(bounds).copy()
            else:
                cls._source = image
        return cls._source

    def image(self) -> pygame.Surface:
        """Return the reef scaled to the screen width, cached after the first use."""
        if self._scaled is None:
            source = self.load_source()
            width = max(1, self.screen_width)
            height = max(1, round(width * source.get_height() / source.get_width()))
            self._scaled = pygame.transform.smoothscale(source, (width, height))
        return self._scaled

    def draw(self, surface: pygame.Surface) -> None:
        """Blit the reef so its bottom edge sits on the bottom of the screen."""
        if not self.enabled:
            return
        image = self.image()
        surface.blit(image, (0, self.screen_height - image.get_height()))
