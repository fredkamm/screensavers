"""Rising bubbles drawn behind the aquarium fish."""

import math
import random
from dataclasses import dataclass

import pygame

MAX_BUBBLES = 40
VENT_COUNT = 5
MIN_RADIUS = 4
MAX_RADIUS = 14
MIN_RISE_SPEED = 28.0
MAX_RISE_SPEED = 76.0
MIN_SPAWN_INTERVAL = 0.12
MAX_SPAWN_INTERVAL = 0.45

_random = random.Random()


@dataclass
class _Bubble:
    """One rising bubble."""

    origin_x: float
    y: float
    radius: int
    rise_speed: float
    drift_amplitude: float
    drift_frequency: float
    drift_phase: float
    age: float = 0.0

    def x(self) -> float:
        """Return the drifted horizontal position."""
        return self.origin_x + self.drift_amplitude * math.sin(
            self.drift_phase + self.age * self.drift_frequency
        )


class BubbleSystem:
    """A capped field of bubbles that can be turned off without removing it."""

    def __init__(self, screen_width: int, screen_height: int, enabled: bool = True) -> None:
        """Prepare vents along the bottom of a screen of the given size."""
        self.enabled = enabled
        self.screen_width = screen_width
        self.screen_height = screen_height
        self._bubbles: list[_Bubble] = []
        self._images: dict[int, pygame.Surface] = {}
        self._vents = _vent_positions(screen_width)
        self._spawn_delay = _random.uniform(MIN_SPAWN_INTERVAL, MAX_SPAWN_INTERVAL)

    def update(self, dt: float) -> None:
        """Spawn and raise bubbles for dt seconds."""
        if not self.enabled:
            return
        alive: list[_Bubble] = []
        for bubble in self._bubbles:
            bubble.age += dt
            bubble.y -= bubble.rise_speed * dt
            if bubble.y + bubble.radius >= 0:
                alive.append(bubble)
        self._bubbles = alive
        self._spawn(dt)

    def draw(self, surface: pygame.Surface) -> None:
        """Blit the cached bubble sprites."""
        if not self.enabled:
            return
        for bubble in self._bubbles:
            image = self._image(bubble.radius)
            surface.blit(image, image.get_rect(center=(round(bubble.x()), round(bubble.y))))

    def _spawn(self, dt: float) -> None:
        """Create bubbles until the interval is spent or the field is full."""
        if len(self._bubbles) >= MAX_BUBBLES:
            self._spawn_delay = _random.uniform(MIN_SPAWN_INTERVAL, MAX_SPAWN_INTERVAL)
            return
        self._spawn_delay -= dt
        while self._spawn_delay <= 0 and len(self._bubbles) < MAX_BUBBLES:
            vent = _random.choice(self._vents)
            radius = _random.randint(MIN_RADIUS, MAX_RADIUS)
            self._bubbles.append(
                _Bubble(
                    origin_x=vent + _random.uniform(-24, 24),
                    y=self.screen_height + radius,
                    radius=radius,
                    rise_speed=_random.uniform(MIN_RISE_SPEED, MAX_RISE_SPEED),
                    drift_amplitude=_random.uniform(4, 14),
                    drift_frequency=_random.uniform(0.6, 1.6),
                    drift_phase=_random.uniform(0, math.tau),
                )
            )
            self._spawn_delay += _random.uniform(MIN_SPAWN_INTERVAL, MAX_SPAWN_INTERVAL)

    def _image(self, radius: int) -> pygame.Surface:
        """Return a cached translucent bubble of this radius."""
        image = self._images.get(radius)
        if image is None:
            image = _render_bubble(radius)
            self._images[radius] = image
        return image


def _vent_positions(screen_width: int) -> list[float]:
    """Return several spawn columns near the bottom, inset from the edges."""
    if screen_width <= 0 or VENT_COUNT <= 1:
        return [screen_width / 2]
    margin = screen_width * 0.14
    span = screen_width - 2 * margin
    return [margin + span * index / (VENT_COUNT - 1) for index in range(VENT_COUNT)]


def _render_bubble(radius: int) -> pygame.Surface:
    """Draw a translucent disc, a thin rim, and a small highlight."""
    size = radius * 2 + 2
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    center = (radius + 1, radius + 1)
    pygame.draw.circle(image, (186, 224, 255, 58), center, radius)
    pygame.draw.circle(image, (226, 242, 255, 170), center, radius, width=1)
    highlight_radius = max(1, radius // 4)
    highlight = (center[0] - radius // 3, center[1] - radius // 3)
    pygame.draw.circle(image, (255, 255, 255, 190), highlight, highlight_radius)
    return image
