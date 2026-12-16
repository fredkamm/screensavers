"""Fullscreen reef background for the aquarium."""

import pygame

from resources import asset_directory

REEF_PATH = asset_directory() / "reef_background.png"


class Scenery:
    """A reef picture that fills the screen without stretching."""

    _source: pygame.Surface | None = None

    def __init__(
        self,
        screen_width: int,
        screen_height: int,
        enabled: bool = True,
        mirrored: bool = False,
    ) -> None:
        """Prepare a background for a screen of the given size.

        mirrored flips the reef left to right once, when the scaled picture is
        first built. Later draws reuse that surface.
        """
        self.enabled = enabled
        self.mirrored = mirrored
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
            scaled = pygame.transform.smoothscale(source, (width, height))
            if self.mirrored:
                scaled = pygame.transform.flip(scaled, True, False)
            # The saver used to clear to black before this blit. Baking that
            # black in once keeps the same pixels when a later frame skips the clear.
            baked = pygame.Surface(scaled.get_size())
            baked.fill((0, 0, 0))
            baked.blit(scaled, (0, 0))
            self._scaled = baked
        return self._scaled

    def to_screen(self, across: float, down: float) -> tuple[float, float]:
        """Map a point in the reef picture, from 0 to 1, onto the screen.

        across is measured on the original picture. A mirrored reef places
        that point on the opposite side.
        """
        image = self.image()
        picture_across = 1.0 - across if self.mirrored else across
        x = (self.screen_width - image.get_width()) / 2 + picture_across * image.get_width()
        y = (self.screen_height - image.get_height()) / 2 + down * image.get_height()
        return x, y

    def covers_screen(self) -> bool:
        """Return whether the cached reef paints every pixel of this monitor."""
        if not self.enabled:
            return False
        image = self.image()
        return image.get_width() >= self.screen_width and image.get_height() >= self.screen_height

    def draw(self, surface: pygame.Surface) -> None:
        """Blit the cached reef, centered, behind everything else."""
        if not self.enabled:
            return
        image = self.image()
        x = (self.screen_width - image.get_width()) // 2
        y = (self.screen_height - image.get_height()) // 2
        surface.blit(image, (x, y))
