"""Artwork locations for a source run of Snowfall."""

import json
import sys
from pathlib import Path


def asset_directory() -> Path:
    """Return the folder that holds backgrounds, masks, and the snow texture.

    A packaged build would read the copy extracted next to the frozen program.
    A source run reads the assets folder beside this module. The process
    working directory is not consulted.
    """
    if getattr(sys, "frozen", False):
        root = Path(sys._MEIPASS)
    else:
        root = Path(__file__).resolve().parent
    return root / "assets"


def load_geometry() -> dict:
    """Return the terrain profiles and mask notes shipped with the scene."""
    path = asset_directory() / "masks" / "scene_geometry.json"
    return json.loads(path.read_text(encoding="utf-8"))
