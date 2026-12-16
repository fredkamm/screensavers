"""Bubbles from the reef and from the tube sponges."""

import math
import random
from dataclasses import dataclass

import pygame

from scenery import Scenery
from stage import world_scale

MAX_BUBBLES = 60
REFERENCE_WIDTH = 2560
MIN_RADIUS = 4
MAX_RADIUS = 15
MIN_RISE_SPEED = 22.0
MAX_RISE_SPEED = 64.0

# Hollow mouths of the orange and yellow tube sponges, in pixels of
# reef_background.png: center x, center y, and the opening's radius.
_TUBE_MOUTHS: tuple[tuple[int, int, int], ...] = (
    (44, 628, 8),
    (65, 660, 7),
    (98, 602, 10),
    (126, 614, 7),
    (136, 692, 6),
    (146, 638, 7),
    (168, 677, 6),
    (320, 692, 6),
    (363, 703, 7),
    (406, 778, 8),
    (412, 811, 7),
)

_random = random.Random()
# Crevice fractions belong to the source picture, not to one monitor.
_crevice_fractions: dict[int, list[tuple[float, float]]] = {}


@dataclass
class _Emitter:
    """A release point with its own cluster timer."""

    x: float
    y: float
    kind: str
    rim_y: float = 0.0
    opening: float = 0.0
    quiet: float = 0.0
    cluster_left: int = 0
    cluster_gap: float = 0.0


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
    rim_y: float
    opening: float
    age: float = 0.0

    def freedom(self) -> float:
        """Return 0 inside a tube and 1 for a free bubble or one that has cleared the rim."""
        if self.opening <= 0:
            return 1.0
        span = max(24.0, self.opening * 4)
        return max(0.0, min(1.0, (self.rim_y - self.y) / span))

    def x(self) -> float:
        """Return the horizontal position. Tube bubbles drift only after they emerge."""
        freed = self.freedom()
        sway = freed * self.drift_amplitude * math.sin(self.drift_phase + self.age * self.drift_frequency)
        wobble = freed * self.wobble_amplitude * math.sin(self.wobble_phase + self.age * self.wobble_frequency)
        return self.origin_x + sway + wobble

    def display_radius(self) -> int:
        """Return the current size, grown a little since the bubble was released."""
        return max(2, round(min(self.radius * 1.55, self.radius + self.age * self.growth)))


class BubbleSystem:
    """A capped field of bubbles from the reef and the tube sponges."""

    _images: dict[tuple[int, int, int], pygame.Surface] = {}

    def __init__(
        self,
        screen_width: int,
        screen_height: int,
        enabled: bool = True,
        scenery: Scenery | None = None,
        density: float = 1.0,
    ) -> None:
        """Place reef and tube emitters for a screen of the given size.

        density 1 keeps the usual bubble cap. Other values scale that cap, and
        0 turns the field off.
        """
        self.enabled = enabled and density > 0
        self.screen_width = screen_width
        self.screen_height = screen_height
        self._scenery = scenery
        scale = world_scale(screen_height)
        self._bubbles: list[_Bubble] = []
        self._radius_min = max(2, round(MIN_RADIUS * scale))
        self._radius_max = max(self._radius_min + 2, round(MAX_RADIUS * scale))
        self._rise_min = MIN_RISE_SPEED * scale
        self._rise_max = MAX_RISE_SPEED * scale
        self._jitter = 10 * scale
        base_cap = max(24, round(MAX_BUBBLES * max(screen_width, 1) / REFERENCE_WIDTH))
        self._cap = base_cap if density == 1 else max(0, round(base_cap * density))
        self._emitters = _build_emitters(scenery, screen_width, screen_height)

    def update(self, dt: float) -> None:
        """Raise bubbles and let each emitter release on its own timer."""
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
        """Blit cached bubbles, hiding the part of a tube bubble still inside the mouth."""
        if not self.enabled:
            return
        for bubble in self._bubbles:
            if layer is not None and bubble.layer != layer:
                continue
            image = self._image(bubble.display_radius(), bubble.alpha, bubble.layer)
            rect = image.get_rect(center=(round(bubble.x()), round(bubble.y)))
            _blit_emerging(surface, image, rect, bubble)

    def _spawn(self, dt: float) -> None:
        """Advance every emitter. One emitter's cluster does not delay the others."""
        for emitter in self._emitters:
            if emitter.cluster_left > 0:
                emitter.cluster_gap -= dt
                while (
                    emitter.cluster_gap <= 0
                    and emitter.cluster_left > 0
                    and len(self._bubbles) < self._cap
                ):
                    self._release(emitter)
                    emitter.cluster_left -= 1
                    emitter.cluster_gap += _random.uniform(0.05, 0.14)
                if emitter.cluster_left <= 0:
                    _arm_quiet(emitter)
                elif len(self._bubbles) >= self._cap:
                    emitter.cluster_gap = max(emitter.cluster_gap, 0.15)
                continue
            emitter.quiet -= dt
            if emitter.quiet > 0 or len(self._bubbles) >= self._cap:
                continue
            emitter.cluster_left = _random.choice((1, 2, 2, 3) if emitter.kind == "tube" else (1, 1, 2))
            emitter.cluster_gap = 0.0

    def _release(self, emitter: _Emitter) -> None:
        """Start one bubble at an emitter."""
        layer = 0 if _random.random() < 0.55 else 1
        if emitter.kind == "tube":
            radius = emitter.opening * _random.uniform(0.28, 0.5)
            if layer == 0:
                radius *= 0.88
            radius = max(2.0, radius)
            origin_x = emitter.x + _random.uniform(-emitter.opening * 0.08, emitter.opening * 0.08)
            y = emitter.y + emitter.opening * _random.uniform(0.12, 0.4)
            rim_y = emitter.rim_y
            opening = emitter.opening
            growth = radius * _random.uniform(0.12, 0.28)
            drift = _random.uniform(6, 16) * (radius / max(opening, 1))
        else:
            radius = _random.uniform(self._radius_min, self._radius_max)
            if layer == 0:
                radius *= 0.85
            origin_x = emitter.x + _random.uniform(-self._jitter, self._jitter)
            y = emitter.y - _random.uniform(0, radius * 0.4)
            rim_y = 0.0
            opening = 0.0
            growth = radius * _random.uniform(0.05, 0.12)
            drift = _random.uniform(4, 16) * (radius / max(self._radius_max, 1))
        self._bubbles.append(
            _Bubble(
                origin_x=origin_x,
                y=y,
                radius=radius,
                growth=growth,
                rise_speed=_random.uniform(self._rise_min, self._rise_max) * (0.75 if layer == 0 else 1.0),
                drift_amplitude=drift,
                drift_frequency=_random.uniform(0.35, 1.1),
                drift_phase=_random.uniform(0, math.tau),
                wobble_amplitude=_random.uniform(0.6, 2.4),
                wobble_frequency=_random.uniform(1.4, 2.8),
                wobble_phase=_random.uniform(0, math.tau),
                alpha=_random.choice((0.72, 0.84, 0.94, 1.0)),
                layer=layer,
                rim_y=rim_y,
                opening=opening,
            )
        )

    def _image(self, radius: int, alpha: float, layer: int) -> pygame.Surface:
        """Return a cached bubble for this size, transparency, and depth."""
        alpha_step = max(1, min(4, round(alpha * 4)))
        key = (radius, alpha_step, layer)
        image = BubbleSystem._images.get(key)
        if image is None:
            depth = 0.82 if layer == 0 else 1.0
            brightness = depth * (0.78 + 0.22 * alpha_step / 4)
            image = _render_bubble(radius, brightness)
            BubbleSystem._images[key] = image
        return image


def _arm_quiet(emitter: _Emitter) -> None:
    """Wait before this emitter's next cluster. Tubes repeat sooner."""
    if emitter.kind == "tube":
        emitter.quiet = _random.uniform(0.9, 2.2)
    else:
        emitter.quiet = _random.uniform(2.4, 5.5)


def _build_emitters(
    scenery: Scenery | None,
    screen_width: int,
    screen_height: int,
) -> tuple[_Emitter, ...]:
    """Combine the fixed tube mouths with crevice emitters spread across the reef."""
    emitters: list[_Emitter] = []
    for tube in _place_tubes(scenery, screen_width, screen_height):
        emitter = _Emitter(x=tube.x, y=tube.y, kind="tube", rim_y=tube.rim_y, opening=tube.opening)
        emitter.quiet = _random.uniform(2.0, 40.0)
        emitters.append(emitter)
    for x, y in _reef_points(scenery, screen_width, screen_height):
        emitter = _Emitter(x=x, y=y, kind="reef")
        emitter.quiet = _random.uniform(3.0, 45.0)
        emitters.append(emitter)
    return tuple(emitters)


def _place_tubes(scenery: Scenery | None, screen_width: int, screen_height: int) -> tuple[_Emitter, ...]:
    """Map the fixed mouth pixels onto the screen, skipping any that are cropped away."""
    if scenery is None:
        width, height = 1672, 941

        def project(px: float, py: float) -> tuple[float, float]:
            return px / width * screen_width, py / height * screen_height

        picture_scale = screen_height / height
    else:
        source = scenery.load_source()
        width, height = source.get_size()
        picture_scale = scenery.image().get_width() / width

        def project(px: float, py: float) -> tuple[float, float]:
            return scenery.to_screen(px / width, py / height)

    placed: list[_Emitter] = []
    for mouth_x, mouth_y, radius in _TUBE_MOUTHS:
        x, y = project(mouth_x, mouth_y)
        rim_source = mouth_y - max(3, round(radius * 0.45))
        _, rim_y = project(mouth_x, rim_source)
        opening = radius * picture_scale
        if -opening <= x <= screen_width + opening and -opening <= y <= screen_height + opening:
            placed.append(_Emitter(x=x, y=y, kind="tube", rim_y=rim_y, opening=opening))
    return tuple(placed)


def _reef_points(
    scenery: Scenery | None,
    screen_width: int,
    screen_height: int,
) -> tuple[tuple[float, float], ...]:
    """Return on-screen crevice points, leaving the tube mouths to the sponge emitters."""
    points: list[tuple[float, float]] = []
    for across, down in _reef_sources(scenery):
        if _near_tube(across, down):
            continue
        if scenery is None:
            x = across * screen_width
            y = screen_height * down
        else:
            x, y = scenery.to_screen(across, down)
        if 0 <= x <= screen_width and 0 <= y <= screen_height:
            points.append((x, y))
    return tuple(points)


def _near_tube(across: float, down: float) -> bool:
    """Return whether a reef point sits on a sponge mouth."""
    for mouth_x, mouth_y, _radius in _TUBE_MOUTHS:
        if abs(across - mouth_x / 1672) < 0.04 and abs(down - mouth_y / 941) < 0.045:
            return True
    return False


def _reef_sources(scenery: Scenery | None) -> list[tuple[float, float]]:
    """Find crevices and rock tops in the reef picture, as fractions of the image.

    The scan is cached on the source surface. Each monitor maps those fractions
    through its own scenery, so a mirrored reef still places bubbles on the
    flipped openings.
    """
    fallback = [(0.18, 0.7), (0.32, 0.8), (0.5, 0.86), (0.68, 0.78), (0.84, 0.72)]
    if scenery is None:
        return fallback
    image = scenery.load_source()
    cached = _crevice_fractions.get(id(image))
    if cached is not None:
        return cached
    found = _scan_crevices(image, fallback)
    _crevice_fractions[id(image)] = found
    return found


def _scan_crevices(image: pygame.Surface, fallback: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Walk the source reef once and return crevice points as image fractions."""
    width, height = image.get_size()
    columns: list[tuple[int, int]] = []
    for x in range(0, width, 4):
        top = None
        for y in range(0, height, 2):
            color = image.get_at((x, y))
            if color.a > 16 and color.r + color.g + color.b > 28:
                top = y
                break
        if top is not None and top > height * 0.28:
            columns.append((x, top))
    if len(columns) < 5:
        return fallback
    chosen: list[tuple[int, int]] = []
    for index, (x, top) in enumerate(columns):
        left = columns[max(0, index - 8)][1]
        right = columns[min(len(columns) - 1, index + 8)][1]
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


def _blit_emerging(
    surface: pygame.Surface,
    image: pygame.Surface,
    rect: pygame.Rect,
    bubble: _Bubble,
) -> None:
    """Draw a bubble, covering whatever is still below a tube rim."""
    if bubble.opening <= 0:
        surface.blit(image, rect)
        return
    rim = round(bubble.rim_y)
    if rect.top >= rim:
        return
    if rect.bottom <= rim:
        surface.blit(image, rect)
        return
    visible_h = min(rect.h, rim - rect.top)
    area = pygame.Rect(0, 0, rect.w, visible_h)
    dest_x = rect.left
    if bubble.freedom() < 1:
        left = round(bubble.origin_x - bubble.opening)
        right = round(bubble.origin_x + bubble.opening)
        src_left = max(0, left - rect.left)
        src_right = min(rect.w, right - rect.left)
        if src_right <= src_left:
            return
        area.x = src_left
        area.w = src_right - src_left
        dest_x = rect.left + src_left
    surface.blit(image, (dest_x, rect.top), area)


def _render_bubble(radius: int, brightness: float) -> pygame.Surface:
    """Draw a translucent bubble with a bright rim and a curved highlight."""
    level = max(0.0, min(1.0, brightness))
    size = radius * 2 + 4
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    center = (radius + 2, radius + 2)

    def color(red: int, green: int, blue: int, alpha: int) -> tuple[int, int, int, int]:
        return (round(red * level), round(green * level), round(blue * level), alpha)

    pygame.draw.circle(image, color(214, 238, 250, 86), center, radius)
    rim = max(1, radius // 6)
    pygame.draw.circle(image, color(244, 250, 255, 220), center, radius, width=rim)
    highlight = pygame.Rect(center[0] - radius + 1, center[1] - radius + 1, radius * 2 - 2, radius * 2 - 2)
    pygame.draw.arc(
        image,
        color(255, 255, 255, 245),
        highlight,
        math.radians(30),
        math.radians(155),
        width=max(2, radius // 4),
    )
    speck = max(2, radius // 4)
    pygame.draw.circle(
        image,
        color(255, 255, 255, 235),
        (center[0] - radius // 3, center[1] - radius // 3),
        speck,
    )
    return image
