"""Open the pygame window for a screensaver, a preview, or development."""

import os

import pygame

from host.win32 import (
    Monitor,
    WindowError,
    client_size,
    cover_screen,
    embed_window,
    enable_dpi_awareness,
    is_window,
    list_monitors,
    virtual_screen,
)

PRIMARY_DISPLAY = 0


def release_display() -> None:
    """Show the cursor again and shut pygame down."""
    if not pygame.get_init():
        return
    try:
        pygame.mouse.set_visible(True)
    except pygame.error:
        pass
    pygame.quit()


def open_primary_fullscreen() -> pygame.Surface:
    """Open the primary display the way the development launch always has."""
    pygame.init()
    sizes = pygame.display.get_desktop_sizes()
    if not sizes:
        raise WindowError("No active displays were reported.")
    return pygame.display.set_mode(sizes[PRIMARY_DISPLAY], pygame.FULLSCREEN, display=PRIMARY_DISPLAY)


def open_screensaver() -> pygame.Surface:
    """Open one borderless window covering every attached display."""
    enable_dpi_awareness()
    # Ask SDL for physical pixels. The aquarium scales each monitor itself.
    os.environ["SDL_WINDOWS_DPI_AWARENESS"] = "permonitorv2"
    os.environ["SDL_WINDOWS_DPI_SCALING"] = "0"
    screen = virtual_screen()
    _reject_empty_layout(screen)
    os.environ["SDL_VIDEO_WINDOW_POS"] = f"{screen.left},{screen.top}"
    pygame.init()
    surface = pygame.display.set_mode((screen.width, screen.height), pygame.NOFRAME)
    hwnd = _pygame_hwnd()
    cover_screen(hwnd, screen)
    return surface


def open_preview(hwnd: int) -> pygame.Surface:
    """Open a borderless window parented to the screensaver preview control."""
    enable_dpi_awareness()
    if not is_window(hwnd):
        raise WindowError("Preview window is not valid.")
    size = client_size(hwnd)
    if size is None:
        raise WindowError("Preview window has no area to draw in.")
    width, height = size
    os.environ["SDL_VIDEO_WINDOW_POS"] = "0,0"
    pygame.init()
    surface = pygame.display.set_mode((width, height), pygame.NOFRAME)
    embed_window(_pygame_hwnd(), hwnd, width, height)
    return surface


def monitors() -> list[Monitor]:
    """Return the displays Windows currently reports."""
    enable_dpi_awareness()
    found = list_monitors()
    if found:
        return found
    return [virtual_screen()]


def window_regions(found: list[Monitor], origin: Monitor) -> tuple[tuple[int, int, int, int, str], ...]:
    """Move monitor rectangles so the virtual desktop's top-left is (0, 0).

    Every active display is included. Pixel sizes are kept as Windows reported
    them, including mixed resolutions and per-monitor DPI.
    """
    return tuple(
        (
            monitor.left - origin.left,
            monitor.top - origin.top,
            monitor.width,
            monitor.height,
            monitor.name,
        )
        for monitor in found
        if monitor.width > 0 and monitor.height > 0
    )


def monitor_layout() -> tuple[tuple[tuple[int, int, int, int], ...], int]:
    """Return each monitor in window pixels, plus the primary monitor's height.

    Window pixels start at the top-left of the virtual desktop, so a monitor
    whose Windows position is negative lands at zero or a small positive offset.
    """
    found = monitors()
    origin = virtual_screen()
    regions = window_regions(found, origin)
    if not regions:
        regions = ((0, 0, origin.width, origin.height),)
    primary = next((monitor for monitor in found if monitor.primary), None)
    scale_height = primary.height if primary is not None else regions[0][3]
    return regions, scale_height


def refit_screensaver() -> tuple[tuple[tuple[int, int, int, int, str], ...], int] | None:
    """Move the saver window onto the displays that are attached right now.

    An empty or failed enumeration leaves the current window alone.
    """
    if not pygame.get_init():
        return None
    try:
        found = monitors()
        origin = virtual_screen()
    except WindowError:
        return None
    if not found or origin.width <= 0 or origin.height <= 0:
        return None
    regions = window_regions(found, origin)
    if not regions:
        return None
    surface = pygame.display.get_surface()
    if surface is None or surface.get_size() != (origin.width, origin.height):
        os.environ["SDL_VIDEO_WINDOW_POS"] = f"{origin.left},{origin.top}"
        try:
            pygame.display.set_mode((max(1, origin.width), max(1, origin.height)), pygame.NOFRAME)
        except pygame.error:
            return None
    try:
        cover_screen(_pygame_hwnd(), origin)
    except WindowError:
        return None
    primary = next((monitor for monitor in found if monitor.primary), found[0])
    return regions, primary.height


def _pygame_hwnd() -> int:
    info = pygame.display.get_wm_info()
    hwnd = int(info.get("window", 0))
    if not hwnd:
        raise WindowError("The display window has no handle.")
    return hwnd


def _reject_empty_layout(screen: Monitor) -> None:
    if screen.width <= 0 or screen.height <= 0:
        raise WindowError("No active displays were reported.")
