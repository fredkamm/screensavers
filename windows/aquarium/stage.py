"""Screen-size scaling for the aquarium.

Speeds and sizes are authored for a 1440-pixel-tall display. Other
resolutions multiply by the screen height so artwork keeps its aspect
ratio and motion covers a similar fraction of the picture.
"""

REFERENCE_HEIGHT = 1440


def world_scale(screen_height: int) -> float:
    """Return the multiplier that maps reference pixels onto this display."""
    if screen_height <= 0:
        return 1.0
    return screen_height / REFERENCE_HEIGHT
