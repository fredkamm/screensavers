"""Fish species available to the aquarium."""

from dataclasses import dataclass
from pathlib import Path

from resources import asset_directory

ASSETS = asset_directory()


@dataclass(frozen=True)
class FishSpecies:
    """Artwork and swim settings for one kind of fish.

    sheet_path is a horizontal sprite sheet whose width divides evenly by
    frame_count. The frames face left.
    """

    name: str
    sheet_path: Path
    frame_count: int
    animation_fps: float
    base_width: int
    min_speed: float
    max_speed: float
    motion: str = "cruise"
    depth_min: float = 0.0
    depth_max: float = 1.0
    max_count: int | None = None

    def __post_init__(self) -> None:
        """Reject a species definition the animator cannot play."""
        if self.frame_count < 1:
            raise ValueError(f"{self.name} frame count must be at least 1.")
        if self.animation_fps <= 0:
            raise ValueError(f"{self.name} animation FPS must be positive.")
        if self.base_width < 1:
            raise ValueError(f"{self.name} base width must be at least 1 pixel.")
        if self.min_speed < 0 or self.max_speed < self.min_speed:
            raise ValueError(f"{self.name} speed range is invalid.")
        if self.motion not in {"cruise", "hover", "glide", "curve", "patrol"}:
            raise ValueError(f"{self.name} motion is invalid.")
        if not 0.0 <= self.depth_min <= self.depth_max <= 1.0:
            raise ValueError(f"{self.name} depth range is invalid.")
        if self.max_count is not None and self.max_count < 1:
            raise ValueError(f"{self.name} population limit is invalid.")


YELLOW_TANG = FishSpecies(
    name="Yellow Tang",
    sheet_path=ASSETS / "yellow_tang_swim.png",
    frame_count=6,
    animation_fps=8,
    base_width=124,
    min_speed=50,
    max_speed=150,
)

CLOWNFISH = FishSpecies(
    name="Clownfish",
    sheet_path=ASSETS / "clownfish_swim.png",
    frame_count=6,
    animation_fps=8,
    base_width=95,
    min_speed=40,
    max_speed=110,
)

BLUE_TANG = FishSpecies(
    name="Blue Tang",
    sheet_path=ASSETS / "blue_tang_swim.png",
    frame_count=6,
    animation_fps=8,
    base_width=115,
    min_speed=60,
    max_speed=160,
)

COPPERBAND_BUTTERFLYFISH = FishSpecies(
    name="Copperband Butterflyfish",
    sheet_path=ASSETS / "butterflyfish_swim.png",
    frame_count=6,
    animation_fps=8,
    base_width=135,
    min_speed=45,
    max_speed=100,
)

LIONFISH = FishSpecies(
    name="Lionfish",
    sheet_path=ASSETS / "lionfish_swim.png",
    frame_count=6,
    animation_fps=6,
    base_width=180,
    min_speed=25,
    max_speed=65,
)

SEAHORSE = FishSpecies(
    name="Seahorse",
    sheet_path=ASSETS / "seahorse_swim.png",
    frame_count=6,
    animation_fps=10,
    base_width=45,
    min_speed=8,
    max_speed=25,
    motion="hover",
    depth_min=0.5,
    depth_max=1.0,
)

STINGRAY = FishSpecies(
    name="Blue-Spotted Stingray",
    sheet_path=ASSETS / "stingray_swim.png",
    frame_count=6,
    animation_fps=8,
    base_width=260,
    min_speed=30,
    max_speed=65,
    motion="glide",
    depth_min=2.0 / 3.0,
    depth_max=1.0,
    max_count=1,
)

REEF_SHARK = FishSpecies(
    name="Blacktip Reef Shark",
    sheet_path=ASSETS / "reef_shark_swim.png",
    frame_count=6,
    animation_fps=8,
    base_width=340,
    min_speed=65,
    max_speed=110,
    motion="patrol",
    max_count=1,
)

EMPEROR_ANGELFISH = FishSpecies(
    name="Emperor Angelfish",
    sheet_path=ASSETS / "angelfish_swim.png",
    frame_count=6,
    animation_fps=8,
    base_width=155,
    min_speed=35,
    max_speed=90,
    motion="curve",
)

ROYAL_GRAMMA = FishSpecies(
    name="Royal Gramma",
    sheet_path=ASSETS / "royal_gramma_swim.png",
    frame_count=6,
    animation_fps=8,
    base_width=85,
    min_speed=40,
    max_speed=85,
)

SPECIES: tuple[FishSpecies, ...] = (
    YELLOW_TANG,
    CLOWNFISH,
    BLUE_TANG,
    COPPERBAND_BUTTERFLYFISH,
    LIONFISH,
    SEAHORSE,
    STINGRAY,
    REEF_SHARK,
    EMPEROR_ANGELFISH,
    ROYAL_GRAMMA,
)
