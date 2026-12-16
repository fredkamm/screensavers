"""Bubbles that rise from the reef."""

import math
import random
from dataclasses import dataclass

import pygame

from scenery import Scenery
from stage import world_scale

MAX_BUBBLES = 36
REFERENCE_WIDTH = 2560
MIN_RADIUS = 3
MAX_RADIUS = 12
MIN_RISE_SPEED = 22.0
MAX_RISE_SPEED = 64.0

_random = random.Random()


@dataclass
class _Bubble:
    """One rising bubble."""

    origin_x: float
    y: float
    radius: float
    growth: float
    rise_speed: float
    drift_amplitude: float
    drift_frequency: float
    drift_phase: float
    wobble_amplitude: float
    wobble_frequency: float
    wobble_phase: float
    alpha: float
    layer: int
    age: float = 0.0

    def x(self) -> float:
        """Return the drifted, slightly wobbling horizontal position."""
        sway = self.drift_amplitude * math.sin(self.drift_phase + self.age * self.drift_frequency)
        wobble = self.wobble_amplitude * math.sin(self.wobble_phase + self.age * self.wobble_frequency)
        return self.origin_x + sway + wobble

    def display_radius(self) -> int:
        """Return the current size, grown a little since the bubble was released."""
        return max(2, round(min(self.radius * 1.35, self.radius + self.age * self.growth)))


class BubbleSystem:
    """A capped field of bubbles released from the reef."""

    def __init__(
        self,
        screen_width: int,
        screen_height: int,
        enabled: bool = True,
        scenery: Scenery | None = None,
    ) -> None:
        """Prepare reef sources for a screen of the given size."""
        self.enabled = enabled
        self.screen_width = screen_width
        self.screen_height = screen_height
        self._scenery = scenery
        scale = world_scale(screen_height)
        self._bubbles: list[_Bubble] = []
        self._images: dict[tuple[int, int, int], pygame.Surface] = {}
        self._radius_min = max(2, round(MIN_RADIUS * scale))
        self._radius_max = max(self._radius_min + 1, round(MAX_RADIUS * scale))
        self._rise_min = MIN_RISE_SPEED * scale
        self._rise_max = MAX_RISE_SPEED * scale
        self._jitter = 10 * scale
        self._cap = min(64, max(18, round(MAX_BUBBLES * max(screen_width, 1) / REFERENCE_WIDTH)))
        self._sources = _reef_sources(scenery)
        self._cluster_left = 0
        self._cluster_gap = 0.0
        self._quiet = _random.uniform(0.8, 2.4)

    def update(self, dt: float) -> None:
        """Raise bubbles and occasionally release a small cluster."""
        if not self.enabled:
            return
        alive: list[_Bubble] = []
        for bubble in self._bubbles:
            bubble.age += dt
            bubble.y -= bubble.rise_speed * dt
            if bubble.y + bubble.display_radius() >= 0:
                alive.append(bubble)
        self._bubbles = alive
        self._spawn(dt)

    def draw(self, surface: pygame.Surface, layer: int | None = None) -> None:
        """Blit the cached bubble sprites, optionally one depth layer."""
        if not self.enabled:
            return
        for bubble in self._bubbles:
            if layer is not None and bubble.layer != layer:
                continue
            image = self._image(bubble.display_radius(), bubble.alpha, bubble.layer)
            surface.blit(image, image.get_rect(center=(round(bubble.x()), round(bubble.y))))

    def _spawn(self, dt: float) -> None:
        """Release bubbles in irregular clusters from the reef."""
        if len(self._bubbles) >= self._cap:
            self._cluster_left = 0
            self._quiet = _random.uniform(1.4, 3.6)
            return
        if self._cluster_left > 0:
            self._cluster_gap -= dt
            while self._cluster_gap <= 0 and self._cluster_left > 0 and len(self._bubbles) < self._cap:
                self._release()
                self._cluster_left -= 1
                self._cluster_gap += _random.uniform(0.05, 0.16)
            if self._cluster_left <= 0:
                self._quiet = _random.uniform(1.5, 4.2)
            return
        self._quiet -= dt
        if self._quiet > 0:
            return
        self._cluster_left = _random.choice((1, 1, 2, 2, 3, 4))
        self._cluster_gap = 0.0

    def _release(self) -> None:
        """Start one bubble at a reef source that is currently on screen."""
        source = self._source_point()
        if source is None:
            return
        x, y = source
        layer = 0 if _random.random() < 0.6 else 1
        radius = _random.uniform(self._radius_min, self._radius_max)
        if layer == 0:
            radius *= 0.8
        self._bubbles.append(
            _Bubble(
                origin_x=x + _random.uniform(-self._jitter, self._jitter),
                y=y - _random.uniform(0, radius),
                radius=radius,
                growth=radius * _random.uniform(0.04, 0.12),
                rise_speed=_random.uniform(self._rise_min, self._rise_max) * (0.72 if layer == 0 else 1.0),
                drift_amplitude=_random.uniform(3, 16) * (radius / max(self._radius_max, 1)),
                drift_frequency=_random.uniform(0.35, 1.1),
                drift_phase=_random.uniform(0, math.tau),
                wobble_amplitude=_random.uniform(0.4, 2.2),
                wobble_frequency=_random.uniform(1.4, 2.8),
                wobble_phase=_random.uniform(0, math.tau),
                alpha=_random.choice((0.45, 0.62, 0.78, 1.0)),
                layer=layer,
            )
        )

    def _source_point(self) -> tuple[float, float] | None:
        """Return a screen point on the reef, or None when every source is hidden."""
        if not self._sources:
            return None
        for _ in range(6):
            across, down = _random.choice(self._sources)
            if self._scenery is None:
                x = across * self.screen_width
                y = self.screen_height * (0.62 + down * 0.3)
            else:
                x, y = self._scenery.to_screen(across, down)
            if 0 <= x <= self.screen_width and 0 <= y <= self.screen_height:
                return x, y
        return None

    def _image(self, radius: int, alpha: float, layer: int) -> pygame.Surface:
        """Return a cached bubble for this size, transparency, and depth."""
        alpha_step = max(1, min(4, round(alpha * 4)))
        key = (radius, alpha_step, layer)
        image = self._images.get(key)
        if image is None:
            brightness = (0.62 if layer == 0 else 1.0) * (alpha_step / 4)
            image = _render_bubble(radius, brightness)
            self._images[key] = image
        return image


def _reef_sources(scenery: Scenery | None) -> list[tuple[float, float]]:
    """Find crevices and rock tops in the reef picture, as fractions of the image."""
    if scenery is None:
        return [(0.18, 0.7), (0.32, 0.8), (0.5, 0.86), (0.68, 0.78), (0.84, 0.72)]
    image = scenery.load_source()
    width, height = image.get_size()
    step = 4
    columns: list[tuple[int, int]] = []
    for x in range(0, width, step):
        top = None
        for y in range(0, height, 2):
            color = image.get_at((x, y))
            if color.a > 16 and color.r + color.g + color.b > 28:
                top = y
                break
        if top is not None and top > height * 0.28:
            columns.append((x, top))
    if len(columns) < 5:
        return [(0.18, 0.7), (0.32, 0.8), (0.5, 0.86), (0.68, 0.78), (0.84, 0.72)]
    chosen: list[tuple[int, int]] = []
    neighbor = 8
    for index, (x, top) in enumerate(columns):
        left = columns[max(0, index - neighbor)][1]
        right = columns[min(len(columns) - 1, index + neighbor)][1]
        if top > left + 12 and top > right + 12:
            chosen.append((x, top))
    for anchor in (0.14, 0.30, 0.46, 0.62, 0.78, 0.90):
        window = [item for item in columns if abs(item[0] / width - anchor) <= 0.07]
        if window:
            chosen.append(max(window, key=lambda item: item[1]))
    spaced: list[tuple[int, int]] = []
    for x, top in sorted(chosen):
        if spaced and x - spaced[-1][0] < 80:
            if top > spaced[-1][1]:
                spaced[-1] = (x, top)
            continue
        spaced.append((x, top))
    return [(x / width, min(0.96, (y + 6) / height)) for x, y in spaced[:10]]


def _render_bubble(radius: int, brightness: float) -> pygame.Surface:
    """Draw a translucent bubble with a rim and a curved highlight."""
    level = max(0.0, min(1.0, brightness))
    size = radius * 2 + 4
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    center = (radius + 2, radius + 2)

    def color(red: int, green: int, blue: int, alpha: int) -> tuple[int, int, int, int]:
        return (round(red * level), round(green * level), round(blue * level), alpha)

    pygame.draw.circle(image, color(198, 228, 242, 42), center, radius)
    rim = max(1, radius // 8)
    pygame.draw.circle(image, color(232, 244, 250, 150), center, radius, width=rim)
    highlight = pygame.Rect(center[0] - radius + 1, center[1] - radius + 1, radius * 2 - 2, radius * 2 - 2)
    pygame.draw.arc(
        image,
        color(255, 255, 255, 200),
        highlight,
        math.radians(35),
        math.radians(145),
        width=max(1, radius // 6),
    )
    speck = max(1, radius // 6)
    pygame.draw.circle(
        image,
        color(255, 255, 255, 170),
        (center[0] - radius // 3, center[1] - radius // 3),
        speck,
    )
    return image
