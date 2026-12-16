"""Fish that swim horizontally across the aquarium."""

import pygame

BODY_COLOR = (232, 148, 42)
TAIL_COLOR = (196, 112, 32)
EYE_COLOR = (16, 20, 28)


class Fish:
    """A fish placeholder that moves with its own velocity and wraps horizontally."""

    BODY_WIDTH = 96
    BODY_HEIGHT = 40
    TAIL_LENGTH = 28
    EYE_RADIUS = 4

    def __init__(
        self,
        position: pygame.Vector2,
        velocity: pygame.Vector2,
        screen_width: int,
        scale: float = 1.0,
    ) -> None:
        """Create a fish at position moving by velocity, in pixels per second.

        scale sizes the body, tail, eye, and horizontal wrap extent.
        """
        self.position = pygame.Vector2(position)
        self.velocity = pygame.Vector2(velocity)
        self.screen_width = screen_width
        self.scale = scale
        self.body_width = round(self.BODY_WIDTH * scale)
        self.body_height = round(self.BODY_HEIGHT * scale)
        self.tail_length = round(self.TAIL_LENGTH * scale)
        self.eye_radius = round(self.EYE_RADIUS * scale)

    def update(self, dt: float) -> None:
        """Move velocity * dt seconds, then wrap past either horizontal edge."""
        self.position += self.velocity * dt
        self._wrap_horizontally()

    def draw(self, surface: pygame.Surface) -> None:
        """Draw a body, tail, and eye centered on the fish position."""
        facing = 1 if self.velocity.x >= 0 else -1
        center_x = round(self.position.x)
        center_y = round(self.position.y)
        half_width = self.body_width // 2
        half_height = self.body_height // 2

        body = pygame.Rect(
            center_x - half_width,
            center_y - half_height,
            self.body_width,
            self.body_height,
        )
        pygame.draw.ellipse(surface, BODY_COLOR, body)

        tail_base_x = center_x - facing * half_width
        tail = (
            (tail_base_x, center_y - half_height // 2),
            (tail_base_x, center_y + half_height // 2),
            (tail_base_x - facing * self.tail_length, center_y),
        )
        pygame.draw.polygon(surface, TAIL_COLOR, tail)

        eye_center = (
            center_x + facing * (half_width // 2),
            center_y - half_height // 4,
        )
        pygame.draw.circle(surface, EYE_COLOR, eye_center, self.eye_radius)

    def _horizontal_extent(self) -> float:
        """Return the distance from the body center to the tail tip."""
        return self.body_width // 2 + self.tail_length

    def _wrap_horizontally(self) -> None:
        """Place the fish just off the opposite edge once it has fully exited."""
        extent = self._horizontal_extent()
        if self.position.x - extent > self.screen_width:
            self.position.x = -extent
        elif self.position.x + extent < 0:
            self.position.x = self.screen_width + extent
