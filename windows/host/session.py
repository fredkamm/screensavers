"""Run a saver window until the host says to stop."""

from typing import Callable, Protocol

import pygame


class SaverApp(Protocol):
    """A screensaver scene that can draw into a window the host created."""

    def start(self, screen: pygame.Surface) -> None:
        """Prepare the scene for this window."""

    def update(self, dt: float) -> None:
        """Advance the scene by dt seconds."""

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the current scene. The host presents it."""

    def stop(self) -> None:
        """Release scene resources. The host still closes pygame."""


StopCheck = Callable[[float, list[pygame.event.Event]], bool]


def present(screen: pygame.Surface, app: SaverApp, should_stop: StopCheck, *, hide_cursor: bool, fps: int = 60) -> None:
    """Run the scene until should_stop asks to leave."""
    if hide_cursor:
        pygame.mouse.set_visible(False)
    pygame.event.clear()
    clock = pygame.time.Clock()
    app.start(screen)
    fps = getattr(app, "frame_rate", fps)
    try:
        while True:
            dt = clock.tick(fps) / 1000
            events = pygame.event.get()
            if should_stop(dt, events):
                break
            app.update(dt)
            current = pygame.display.get_surface() or screen
            app.draw(current)
            pygame.display.flip()
    finally:
        app.stop()
        if hide_cursor:
            pygame.mouse.set_visible(True)
