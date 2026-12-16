"""Decide when a running screensaver should close."""

import pygame

from host.win32 import is_window


class ActivityExit:
    """Close after a real key, click, or mouse movement.

    Windows and pygame both generate mouse motion while the window is opening.
    Those events are ignored for a short grace period, and the cursor has to
    travel a few pixels from where it settled before motion counts.
    """

    GRACE_SECONDS = 1.0
    MOVE_PIXELS = 12

    def __init__(self) -> None:
        self.elapsed = 0.0
        self.anchor: tuple[int, int] | None = None

    def __call__(self, dt: float, events: list[pygame.event.Event]) -> bool:
        self.elapsed += dt
        if self.anchor is None and self.elapsed >= self.GRACE_SECONDS:
            self.anchor = pygame.mouse.get_pos()
        for event in events:
            if event.type == pygame.QUIT:
                return True
            if self.anchor is None:
                continue
            if event.type in {pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL}:
                return True
            if event.type == pygame.MOUSEMOTION:
                origin_x, origin_y = self.anchor
                distance = (event.pos[0] - origin_x) ** 2 + (event.pos[1] - origin_y) ** 2
                if distance >= self.MOVE_PIXELS ** 2:
                    return True
        return False


class PreviewExit:
    """Close a preview when its parent window is gone."""

    def __init__(self, hwnd: int) -> None:
        self.hwnd = hwnd

    def __call__(self, _dt: float, events: list[pygame.event.Event]) -> bool:
        if not is_window(self.hwnd):
            return True
        return any(event.type == pygame.QUIT for event in events)
