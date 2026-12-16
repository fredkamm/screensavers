"""Aquarium settings stored under the user's local application data."""

import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

from species import SPECIES

DEFAULT_POPULATION = 26
DEFAULT_SPEED = 1.0
DEFAULT_BUBBLE_DENSITY = 1.0
DEFAULT_SCENERY = True
DEFAULT_FRAME_RATE = 60
FRAME_RATES = (60, 30)
POPULATION_RANGE = (0, 40)
SPEED_RANGE = (0.5, 2.0)
BUBBLE_DENSITY_RANGE = (0.0, 2.0)
_REQUIRED = ("population", "speed", "bubble_density", "scenery", "species")
_OPTIONAL = ("frame_rate",)


class ValidationError(ValueError):
    """Settings text or values the aquarium will not keep."""


def species_names() -> tuple[str, ...]:
    """Return the species names in display order."""
    return tuple(species.name for species in SPECIES)


def _default_species() -> dict[str, bool]:
    return {name: True for name in species_names()}


def settings_path(root: Path | None = None) -> Path:
    """Return the JSON file used for this user's aquarium settings."""
    if root is None:
        local = os.environ.get("LOCALAPPDATA")
        root = Path(local) if local else Path.home() / "AppData" / "Local"
    return root / "Screensavers" / "Aquarium" / "settings.json"


@dataclass(frozen=True)
class AquariumSettings:
    """Values that change the tank without changing how it is drawn."""

    population: int = DEFAULT_POPULATION
    speed: float = DEFAULT_SPEED
    bubble_density: float = DEFAULT_BUBBLE_DENSITY
    scenery: bool = DEFAULT_SCENERY
    species: dict[str, bool] = field(default_factory=_default_species)
    frame_rate: int = DEFAULT_FRAME_RATE

    def to_dict(self) -> dict:
        """Return JSON-ready values with every species listed."""
        return {
            "population": self.population,
            "speed": self.speed,
            "bubble_density": self.bubble_density,
            "scenery": self.scenery,
            "species": {name: self.species[name] for name in species_names()},
            "frame_rate": self.frame_rate,
        }

    @classmethod
    def from_dict(cls, data: object) -> "AquariumSettings":
        """Build settings from parsed JSON, or raise ValidationError."""
        if not isinstance(data, dict):
            raise ValidationError("Settings must be an object.")
        unexpected = set(data) - set(_REQUIRED) - set(_OPTIONAL)
        if unexpected:
            name = sorted(unexpected)[0]
            raise ValidationError(f"Unrecognized setting: {name}.")
        missing = set(_REQUIRED) - set(data)
        if missing:
            name = sorted(missing)[0]
            raise ValidationError(f"Missing setting: {name}.")
        return cls(
            population=_population(data["population"]),
            speed=_number(data["speed"], "Swimming speed", SPEED_RANGE),
            bubble_density=_number(data["bubble_density"], "Bubble density", BUBBLE_DENSITY_RANGE),
            scenery=_boolean(data["scenery"], "Scenery visibility"),
            species=_species(data["species"]),
            frame_rate=_frame_rate(data["frame_rate"]) if "frame_rate" in data else DEFAULT_FRAME_RATE,
        )


def load_settings(path: Path | None = None) -> AquariumSettings:
    """Return saved settings, or the built-in aquarium when the file is missing or invalid."""
    settings, _found = read_settings(path)
    return settings


def read_settings(path: Path | None = None) -> tuple[AquariumSettings, bool]:
    """Return settings and whether they came from a valid saved file.

    A missing or invalid file is not a user choice. Callers can then scale the
    built-in population to the attached displays.
    """
    file = settings_path() if path is None else path
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
        return AquariumSettings.from_dict(data), True
    except (OSError, json.JSONDecodeError, ValidationError, TypeError, ValueError):
        return AquariumSettings(), False


def save_settings(settings: AquariumSettings, path: Path | None = None) -> None:
    """Validate and write settings. The previous file is replaced only after the write finishes."""
    checked = AquariumSettings.from_dict(settings.to_dict())
    file = settings_path() if path is None else path
    file.parent.mkdir(parents=True, exist_ok=True)
    temporary = file.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(checked.to_dict(), indent=2) + "\n", encoding="utf-8")
    temporary.replace(file)


def _population(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError("Fish population must be a whole number from 0 to 40.")
    low, high = POPULATION_RANGE
    if value < low or value > high:
        raise ValidationError("Fish population must be a whole number from 0 to 40.")
    return value


def _number(value: object, label: str, bounds: tuple[float, float]) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{label} must be a number from {bounds[0]} to {bounds[1]}.")
    number = float(value)
    if not math.isfinite(number) or number < bounds[0] or number > bounds[1]:
        raise ValidationError(f"{label} must be a number from {bounds[0]} to {bounds[1]}.")
    return number


def _frame_rate(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value not in FRAME_RATES:
        raise ValidationError("Frame rate must be 30 or 60.")
    return value


def _boolean(value: object, label: str) -> bool:
    if not isinstance(value, bool):
        raise ValidationError(f"{label} must be true or false.")
    return value


def _species(value: object) -> dict[str, bool]:
    if not isinstance(value, dict):
        raise ValidationError("Species settings must list every species.")
    expected = set(species_names())
    if set(value) != expected:
        unknown = set(value) - expected
        if unknown:
            raise ValidationError(f"Unknown species: {sorted(unknown)[0]}.")
        raise ValidationError("Species settings must list every species.")
    enabled: dict[str, bool] = {}
    for name in species_names():
        flag = value[name]
        if not isinstance(flag, bool):
            raise ValidationError("Species visibility must be true or false.")
        enabled[name] = flag
    return enabled
