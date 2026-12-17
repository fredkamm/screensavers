"""Tunable values for the Snowfall scene.

Times are seconds from the start of a session. Depth is 0 at the bare
landscape and 1 at the deepest snow the masks allow. Particle speeds are
authored for a 1080-pixel-tall display and scaled with the window.
"""

REFERENCE_WIDTH = 1920
REFERENCE_HEIGHT = 1080
REFERENCE_AREA = REFERENCE_WIDTH * REFERENCE_HEIGHT

MAX_DEPTH = 1.0
ACCUMULATION_DONE = 300.0
FRAME_RATES = (30, 60)
DEFAULT_FRAME_RATE = 60

# How far a flake's horizontal drift and gust are allowed to push, in pixels
# per second at the reference height, before the layer wind factor.
WIND_SPEED = 150.0
GUST_SPEED = 120.0

# Extra global depth added when more flakes cross the snow line than the
# weather intensity already accounts for. The schedule still leads.
LANDING_RATE = 36.0
BONUS_SCALE = 0.000012
BONUS_CAP = 0.05

MAX_PARTICLES = 2800
SPRITES_PER_LAYER = 6
PARTICLE_STEP = 1.0 / 60.0

# How long a finished landscape takes to replace the one on screen.
# The blend is what keeps the snow line and the sky from popping.
FADE_SECONDS = 0.45

# Reveal values are darkened slightly so a full-depth field (255) still
# clears the brightest bank pixels after the mask is multiplied in.
REVEAL_SCALE = 230
WIND_BIAS = 22
DEPOSIT_BIAS = 16


class LayerSpec:
    """One falling-snow depth band."""

    def __init__(
        self,
        name: str,
        count: int,
        speed_min: float,
        speed_max: float,
        wind_factor: float,
        drift: float,
        radius_min: int,
        radius_max: int,
        alpha_min: int,
        alpha_max: int,
    ) -> None:
        self.name = name
        self.count = count
        self.speed_min = speed_min
        self.speed_max = speed_max
        self.wind_factor = wind_factor
        self.drift = drift
        self.radius_min = radius_min
        self.radius_max = radius_max
        self.alpha_min = alpha_min
        self.alpha_max = alpha_max


LAYERS = (
    LayerSpec("far", 980, 26.0, 48.0, 0.34, 18.0, 1, 2, 150, 210),
    LayerSpec("mid", 460, 54.0, 92.0, 0.72, 34.0, 3, 6, 130, 190),
    LayerSpec("near", 150, 100.0, 160.0, 1.15, 56.0, 8, 15, 170, 235),
)
