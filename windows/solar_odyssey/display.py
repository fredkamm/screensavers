"""One window, one scene, one viewport per monitor.

The eye sits on the center of the primary display. Every other display is an
off-axis slice of that same view, so a planet that crosses a bezel continues
on the next screen instead of being drawn a second time.

Monitor rectangles come from the shared Windows host. This module does not
change that host.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np

from geometry import frustum


@dataclass(frozen=True)
class Region:
    """A monitor rectangle in window pixels. Y grows downward, as Windows reports it."""

    x: int
    y: int
    width: int
    height: int
    name: str = ""
    primary: bool = False


@dataclass(frozen=True)
class Viewport:
    """Gl viewport (origin bottom-left) and the projection for that monitor."""

    x: int
    y: int
    width: int
    height: int
    projection: np.ndarray
    name: str
    primary: bool


def window_size(regions: list[Region]) -> tuple[int, int]:
    if not regions:
        raise ValueError("A layout needs at least one display.")
    width = max(region.x + region.width for region in regions)
    height = max(region.y + region.height for region in regions)
    return int(width), int(height)


def plane_distance(primary: Region, fov_y: float) -> float:
    """How far the eye sits behind the primary center, in window pixels."""
    return (primary.height * 0.5) / float(np.tan(fov_y * 0.5))


def layout_viewports(
    regions: list[Region],
    *,
    fov_y_deg: float = 50.0,
    near: float = 0.08,
    far: float = 16000.0,
) -> list[Viewport]:
    """Project every region from one eye. There is no monitor-count cap."""
    if not regions:
        raise ValueError("A layout needs at least one display.")
    # Window pixels start at the virtual desktop's top-left, including when
    # Windows reported that corner with a negative coordinate.
    min_x = min(region.x for region in regions)
    min_y = min(region.y for region in regions)
    if min_x != 0 or min_y != 0:
        regions = [
            Region(region.x - min_x, region.y - min_y, region.width, region.height, region.name, region.primary)
            for region in regions
        ]
    primary = next((region for region in regions if region.primary), regions[0])
    if primary.width <= 0 or primary.height <= 0:
        raise ValueError("The primary display has no area.")
    fov_y = np.deg2rad(fov_y_deg)
    distance = plane_distance(primary, fov_y)
    center_x = primary.x + primary.width * 0.5
    center_y = primary.y + primary.height * 0.5
    width, height = window_size(regions)
    viewports: list[Viewport] = []
    for region in regions:
        if region.width <= 0 or region.height <= 0:
            continue
        # Desktop Y grows down. The view plane's Y grows up, and so does the GL viewport.
        left = region.x - center_x
        right = region.x + region.width - center_x
        top = center_y - region.y
        bottom = center_y - (region.y + region.height)
        scale = near / distance
        projection = frustum(left * scale, right * scale, bottom * scale, top * scale, near, far)
        is_primary = (
            region.x == primary.x
            and region.y == primary.y
            and region.width == primary.width
            and region.height == primary.height
            and region.name == primary.name
        )
        viewports.append(
            Viewport(
                x=int(region.x),
                y=int(height - (region.y + region.height)),
                width=int(region.width),
                height=int(region.height),
                projection=projection,
                name=region.name,
                primary=is_primary,
            )
        )
    return viewports


def regions_from_host() -> list[Region]:
    """Read the displays Windows currently has attached."""
    from host.display import monitors, virtual_screen

    found = monitors()
    origin = virtual_screen()
    regions = [
        Region(
            x=monitor.left - origin.left,
            y=monitor.top - origin.top,
            width=monitor.width,
            height=monitor.height,
            name=monitor.name,
            primary=monitor.primary,
        )
        for monitor in found
        if monitor.width > 0 and monitor.height > 0
    ]
    if not regions:
        screen = virtual_screen()
        regions = [Region(0, 0, screen.width, screen.height, name=screen.name, primary=True)]
    if not any(region.primary for region in regions):
        regions[0] = Region(regions[0].x, regions[0].y, regions[0].width, regions[0].height, regions[0].name, True)
    return regions


def open_gl_window(all_monitors: bool) -> tuple[object, list[Region]]:
    """Open one OpenGL window. All-monitor mode covers the virtual desktop."""
    import pygame
    from host.win32 import cover_screen, enable_dpi_awareness, virtual_screen

    enable_dpi_awareness()
    os.environ["SDL_WINDOWS_DPI_AWARENESS"] = "permonitorv2"
    os.environ["SDL_WINDOWS_DPI_SCALING"] = "0"
    pygame.init()
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
    if all_monitors:
        screen = virtual_screen()
        os.environ["SDL_VIDEO_WINDOW_POS"] = f"{screen.left},{screen.top}"
        pygame.display.set_mode((max(1, screen.width), max(1, screen.height)), pygame.OPENGL | pygame.DOUBLEBUF | pygame.NOFRAME)
        hwnd = int(pygame.display.get_wm_info().get("window", 0))
        cover_screen(hwnd, screen)
        regions = regions_from_host()
    else:
        sizes = pygame.display.get_desktop_sizes()
        if not sizes:
            raise RuntimeError("No active displays were reported.")
        width, height = sizes[0]
        pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF | pygame.FULLSCREEN)
        regions = [Region(0, 0, width, height, name="primary", primary=True)]
    pygame.mouse.set_visible(False)
    import moderngl

    context = moderngl.create_context()
    return context, regions
