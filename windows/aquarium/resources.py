"""Artwork locations for a source run and the packaged screensaver."""

import sys
from pathlib import Path


def asset_directory() -> Path:
    """Return the folder that holds the sprite sheets and the reef picture.

    A packaged build reads the copy extracted next to the frozen program.
    A source run reads the assets folder beside this module. The process
    working directory is not consulted.
    """
    if getattr(sys, "frozen", False):
        root = Path(sys._MEIPASS)
    else:
        root = Path(__file__).resolve().parent
    return root / "assets"
