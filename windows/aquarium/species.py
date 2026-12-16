"""Fish species available to the aquarium."""

from dataclasses import dataclass
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"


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

SPECIES: tuple[FishSpecies, ...] = (YELLOW_TANG, CLOWNFISH, BLUE_TANG)
