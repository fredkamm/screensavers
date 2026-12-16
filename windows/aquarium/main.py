"""Aquarium screensaver.

`python windows/aquarium/main.py` with no arguments opens the fullscreen
development view and closes on Escape. The packaged screensaver opens settings
when it is started with no arguments. Windows starts a screensaver with /s,
opens its settings with /c, and asks for the small preview with /p followed by
a window handle.
"""

import os
import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame

from engine import AquariumApp, DisplayWatch, escape_should_stop
from host.activity import ActivityExit, PreviewExit
from host.arguments import ArgumentError, select_launch
from host.display import (
    monitor_layout,
    open_preview,
    open_primary_fullscreen,
    open_screensaver,
    refit_screensaver,
    release_display,
)
from host.session import present
from host.win32 import WindowError


def main(argv: list[str] | None = None) -> int:
    """Run the mode selected by the command line."""
    if getattr(sys, "frozen", False) and os.environ.get("AQUARIUM_VERIFY_ASSETS") == "1":
        return 0 if _bundled_assets_present() else 1
    arguments = list(sys.argv[1:] if argv is None else argv)
    try:
        request = select_launch(arguments, packaged=bool(getattr(sys, "frozen", False)))
    except ArgumentError as error:
        _report(str(error))
        return 1
    if request.mode == "configure":
        from settings_dialog import show_settings_dialog

        show_settings_dialog(request.parent_hwnd)
        return 0
    if request.mode == "password":
        return 0
    if request.mode == "preview":
        hwnd = request.preview_hwnd
        if not hwnd:
            _report("Preview mode requires a window handle.")
            return 1
        return _run_window(lambda: open_preview(hwnd), PreviewExit(hwnd), False)
    if request.mode == "screensaver":
        regions, scale_height = monitor_layout()
        app = AquariumApp(regions=regions, scale_height=scale_height, scale_population=True)
        return _run_window(open_screensaver, ActivityExit(), True, DisplayWatch(app, refit_screensaver))
    return _run_develop()


def _run_develop() -> int:
    try:
        screen = open_primary_fullscreen()
        present(screen, AquariumApp(scale_population=True), escape_should_stop, hide_cursor=True)
        return 0
    finally:
        release_display()


def _run_window(open_screen, should_stop, hide_cursor: bool, app: AquariumApp | None = None) -> int:
    try:
        screen = open_screen()
        present(screen, app or AquariumApp(), should_stop, hide_cursor=hide_cursor)
        return 0
    except (WindowError, pygame.error) as error:
        _report(str(error))
        return 1
    finally:
        release_display()


def _bundled_assets_present() -> bool:
    """Return whether every shipped picture can be opened from its stored path."""
    from scenery import REEF_PATH
    from species import SPECIES

    pictures = [REEF_PATH, *(species.sheet_path for species in SPECIES)]
    return all(path.is_file() and path.stat().st_size > 0 for path in pictures)


def _report(message: str) -> None:
    """Write a startup error when a console is attached."""
    if sys.stderr is not None:
        print(message, file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
