"""Aquarium screensaver.

With no arguments, this opens the fullscreen development view and closes on Escape.
Windows starts a screensaver with /s, opens its settings with /c, and asks for the
small preview with /p followed by a window handle.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame

from engine import AquariumApp, DisplayWatch, escape_should_stop
from host.activity import ActivityExit, PreviewExit
from host.arguments import ArgumentError, parse_arguments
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
    arguments = list(sys.argv[1:] if argv is None else argv)
    try:
        request = parse_arguments(arguments)
    except ArgumentError as error:
        print(error, file=sys.stderr)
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
            print("Preview mode requires a window handle.", file=sys.stderr)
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
        print(error, file=sys.stderr)
        return 1
    finally:
        release_display()


if __name__ == "__main__":
    raise SystemExit(main())
