"""Snowfall screensaver.

`python windows/snowfall/main.py` opens the fullscreen development view and
closes on Escape. `--time` seeks the storm. `--rate` runs that clock faster.
`--fps 30` caps the view at 30 frames per second. Packaging is not wired up.
"""

import argparse
import os
import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame

from host.display import WindowError, open_primary_fullscreen, release_display
from host.session import present
from scene import SnowfallApp


def main(argv: list[str] | None = None) -> int:
    """Run the development view, or write stills and exit."""
    args = _parse(sys.argv[1:] if argv is None else argv)
    if args.capture is not None:
        return _capture(args)
    app = _app(args)
    try:
        screen = open_primary_fullscreen()
        pygame.display.set_caption("Snowfall")
        present(screen, app, _escape, hide_cursor=True)
        return 0
    except (WindowError, pygame.error) as error:
        _report(str(error))
        return 1
    finally:
        release_display()


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Snowfall development view")
    parser.add_argument("--time", type=float, default=0.0, help="start this many seconds into the storm")
    parser.add_argument("--rate", type=float, default=1.0, help="multiply the weather clock")
    parser.add_argument("--fps", type=int, choices=(30, 60), default=60, help="cap the development view")
    parser.add_argument("--seed", type=int, default=1, help="repeat the same flakes")
    parser.add_argument(
        "--capture",
        type=str,
        help="comma-separated seconds to render into windows/snowfall/screenshots, then exit",
    )
    parser.add_argument("--size", type=str, default="1920x1080", help="size for --capture, WIDTHxHEIGHT")
    args = parser.parse_args(argv)
    if args.time < 0.0:
        parser.error("--time must be zero or greater")
    if args.rate <= 0.0:
        parser.error("--rate must be positive")
    return args


def _app(args: argparse.Namespace, start_time: float | None = None) -> SnowfallApp:
    return SnowfallApp(
        seed=args.seed,
        start_time=args.time if start_time is None else start_time,
        time_scale=args.rate,
        frame_rate=args.fps,
    )


def _capture(args: argparse.Namespace) -> int:
    width, height = _size(args.size)
    folder = Path(__file__).resolve().parent / "screenshots"
    folder.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    try:
        screen = pygame.display.set_mode((width, height))
        for second in _times(args.capture):
            app = _app(args, second)
            app.start(screen)
            app.draw(screen)
            path = folder / _filename(second)
            pygame.image.save(screen, str(path))
            app.stop()
            print(path)
        return 0
    except pygame.error as error:
        _report(str(error))
        return 1
    finally:
        release_display()


def _times(text: str) -> list[float]:
    values = []
    for piece in text.split(","):
        piece = piece.strip()
        if not piece:
            continue
        value = float(piece)
        if value < 0.0:
            raise SystemExit("capture times must be zero or greater")
        values.append(value)
    if not values:
        raise SystemExit("capture needs at least one time")
    return values


def _filename(second: float) -> str:
    if second <= 0.0:
        return "startup.png"
    if second == int(second):
        return f"{int(second)}s.png"
    return f"{second:g}s.png"


def _size(text: str) -> tuple[int, int]:
    width_text, separator, height_text = text.lower().partition("x")
    if not separator:
        raise SystemExit("--size must look like 1920x1080")
    width = int(width_text)
    height = int(height_text)
    if width < 16 or height < 16:
        raise SystemExit("--size is too small")
    return width, height


def _escape(_dt: float, events: list[pygame.event.Event]) -> bool:
    """Close the development view on Escape or when its window is closed."""
    return any(
        event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE)
        for event in events
    )


def _report(message: str) -> None:
    if sys.stderr is not None:
        print(message, file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
