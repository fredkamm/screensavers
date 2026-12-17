"""Falling snow. Movement is independent of how it is drawn."""

from dataclasses import dataclass
import math
import random

import pygame

from constants import (
    GUST_SPEED,
    LAYERS,
    MAX_PARTICLES,
    PARTICLE_STEP,
    REFERENCE_AREA,
    REFERENCE_HEIGHT,
    SPRITES_PER_LAYER,
    WIND_SPEED,
    LayerSpec,
)


@dataclass
class Flake:
    """One snowflake. Coordinates are pixels; y grows downward."""

    x: float
    y: float
    layer: int
    speed: float
    wind_factor: float
    drift: float
    frequency: float
    phase: float
    sprite: int


class SnowField:
    """A bounded field of flakes driven by wind, gusts, and intensity.

    Pass a constant seed to replay the same paths. Steps of 1/60 and 1/30
    second land on the same positions when the drivers stay constant, because
    longer steps are split into 1/60 second moves.
    """

    def __init__(self, width: int, height: int, seed: int = 1, scale: float | None = None) -> None:
        self.width = max(1, width)
        self.height = max(1, height)
        self.scale = scale if scale is not None else self.height / REFERENCE_HEIGHT
        self.rng = random.Random(seed)
        self.time = 0.0
        self.layers: list[list[Flake]] = [[] for _ in LAYERS]
        self._spare: list[list[Flake]] = [[] for _ in LAYERS]
        self.landings: list[float] = []
        self.max_count = self._cap()

    def _targets(self, intensity: float) -> list[int]:
        raw = [self.target_count(index, intensity) for index in range(len(LAYERS))]
        total = sum(raw)
        if total <= self.max_count or total == 0:
            return raw
        scaled = [int(value * self.max_count / total) for value in raw]
        scaled[0] += self.max_count - sum(scaled)
        return scaled

    def count(self) -> int:
        """Return how many flakes are alive."""
        return sum(len(layer) for layer in self.layers)

    def flakes(self) -> list[Flake]:
        """Return every flake, far layer first."""
        found: list[Flake] = []
        for layer in self.layers:
            found.extend(layer)
        return found

    def target_count(self, layer: int, intensity: float) -> int:
        """Return how many flakes this layer should hold at this intensity."""
        if intensity <= 0.0:
            return 0
        spec = LAYERS[layer]
        area_scale = min(1.6, (self.width * self.height) / REFERENCE_AREA)
        wanted = int(round(spec.count * area_scale * intensity))
        return max(0, wanted)

    def fill(self, intensity: float, wind_x: float) -> None:
        """Scatter a steady field through the view for a seek or a still."""
        self.layers = [[] for _ in LAYERS]
        for index, spec in enumerate(LAYERS):
            for _ in range(self._targets(intensity)[index]):
                self.layers[index].append(self._make(index, spec, in_view=True, wind_x=wind_x))

    def update(
        self,
        dt: float,
        *,
        intensity: float,
        wind_x: float,
        wind_strength: float,
        gust: float,
        ground_at=None,
        coarse: bool = False,
        fall: float = 1.0,
    ) -> None:
        """Advance every flake by dt seconds and record snowline crossings.

        ``fall`` scales every layer's vertical speed together, so a calm
        opening and a blizzard share one storm factor without reordering layers.
        """
        if dt <= 0.0:
            return
        dt = min(float(dt), 2.0)
        self.landings.clear()
        if coarse and dt > PARTICLE_STEP * 2:
            step = dt / 3.0
            for _ in range(3):
                self._move(step, intensity, wind_x, wind_strength, gust, ground_at, fall)
            return
        left = dt
        while left > 1e-9:
            step = PARTICLE_STEP if left > PARTICLE_STEP else left
            self._move(step, intensity, wind_x, wind_strength, gust, ground_at, fall)
            left -= step

    def _cap(self) -> int:
        area_scale = min(1.6, (self.width * self.height) / REFERENCE_AREA)
        return max(1, int(MAX_PARTICLES * area_scale))

    def _make(self, index: int, spec: LayerSpec, *, in_view: bool, wind_x: float) -> Flake:
        scale = self.scale
        if in_view:
            y = self.rng.uniform(-0.12 * self.height, self.height + 8.0)
            x = self.rng.uniform(-24.0 * scale, self.width + 24.0 * scale)
        else:
            y = -self.rng.uniform(4.0, 140.0 * scale)
            x = self._entry_x(wind_x)
        return Flake(
            x=x,
            y=y,
            layer=index,
            speed=self.rng.uniform(spec.speed_min, spec.speed_max) * scale,
            wind_factor=spec.wind_factor * self.rng.uniform(0.82, 1.18),
            drift=spec.drift * scale * self.rng.uniform(0.55, 1.25),
            frequency=self.rng.uniform(0.35, 1.15),
            phase=self.rng.uniform(0.0, math.tau),
            sprite=self.rng.randrange(SPRITES_PER_LAYER),
        )

    def _entry_x(self, wind_x: float) -> float:
        margin = 72.0 * self.scale
        if self.rng.random() < 0.72 or abs(wind_x) < 0.2:
            return self.rng.uniform(-margin, self.width + margin)
        if wind_x > 0.0:
            return self.rng.uniform(-margin, self.width * 0.22)
        return self.rng.uniform(self.width * 0.78, self.width + margin)

    def _offscreen(self, flake: Flake) -> bool:
        margin = 160.0 * self.scale
        if flake.y > self.height + 36.0 * self.scale:
            return True
        if flake.y < -420.0 * self.scale:
            return True
        if flake.x < -margin or flake.x > self.width + margin:
            return True
        return False

    def _move(self, dt, intensity, wind_x, wind_strength, gust, ground_at, fall) -> None:
        self.time += dt
        now = self.time
        sustained = wind_x * wind_strength * WIND_SPEED * self.scale
        gust_push = wind_x * gust * GUST_SPEED * self.scale
        targets = self._targets(intensity)
        width = self.width
        height = self.height
        margin = 160.0 * self.scale
        floor = height + 36.0 * self.scale
        ceiling = -420.0 * self.scale
        sine = math.sin
        landings = self.landings
        for index, spec in enumerate(LAYERS):
            target = targets[index]
            kept = self._spare[index]
            kept.clear()
            for flake in self.layers[index]:
                sway = sine(now * flake.frequency + flake.phase)
                sway_b = sine(now * flake.frequency * 0.41 + flake.phase * 2.3)
                previous_y = flake.y
                flake.x += (sustained + gust_push) * flake.wind_factor * dt
                flake.x += (sway * 0.78 + sway_b * 0.22) * flake.drift * dt
                flake.y += flake.speed * fall * (0.9 + 0.1 * sway_b) * dt
                if ground_at is not None and 0.0 <= flake.x <= width:
                    ground_y = ground_at(flake.x)
                    if ground_y is not None and flake.y >= ground_y:
                        if previous_y < ground_y:
                            landings.append(flake.x)
                        continue
                flake_x = flake.x
                flake_y = flake.y
                if flake_y > floor or flake_y < ceiling or flake_x < -margin or flake_x > width + margin:
                    continue
                kept.append(flake)
            deficit = target - len(kept)
            if deficit > 0:
                # New flakes enter from beyond the frame, a handful at a time.
                spawn = self._make
                for _ in range(min(deficit, 8)):
                    kept.append(spawn(index, spec, in_view=False, wind_x=wind_x))
            self.layers[index], self._spare[index] = kept, self.layers[index]
        self._enforce_cap()

    def _enforce_cap(self) -> None:
        extra = self.count() - self.max_count
        for layer in reversed(self.layers):
            if extra <= 0:
                return
            drop = min(extra, len(layer))
            del layer[:drop]
            extra -= drop


def _make_sprite(rng: random.Random, radius: int, alpha: int) -> pygame.Surface:
    """Build one flake. Distant ones are specks. Near ones are six-armed crystals.

    A short blur on the largest crystals takes the pixel steps off the arms
    without turning the flake back into a disc.
    """
    if radius <= 2:
        sprite = pygame.Surface((5, 5), pygame.SRCALPHA)
        shade = (236, 242, 255, alpha)
        sprite.set_at((2, 2), shade)
        sprite.set_at((1, 2), (236, 242, 255, alpha // 2))
        sprite.set_at((2, 1), (236, 242, 255, alpha // 2))
        sprite.set_at((3, 2), (236, 242, 255, alpha // 3))
        return sprite.convert_alpha()
    size = radius * 2 + 10
    sprite = pygame.Surface((size, size), pygame.SRCALPHA)
    center = size * 0.5
    turn = rng.random() * math.tau
    color = (246, 250, 255, alpha)
    length = float(radius)
    for arm in range(6):
        angle = turn + arm * (math.tau / 6.0)
        end_x = center + math.cos(angle) * length
        end_y = center + math.sin(angle) * length
        pygame.draw.line(sprite, color, (center, center), (end_x, end_y), 1)
        if radius < 7:
            continue
        branch_at = rng.uniform(0.42, 0.68)
        base_x = center + math.cos(angle) * length * branch_at
        base_y = center + math.sin(angle) * length * branch_at
        twig = length * rng.uniform(0.28, 0.46)
        spread = rng.uniform(0.75, 1.05)
        for sign in (-1.0, 1.0):
            twig_angle = angle + sign * spread
            tip_x = base_x + math.cos(twig_angle) * twig
            tip_y = base_y + math.sin(twig_angle) * twig
            pygame.draw.line(sprite, color, (base_x, base_y), (tip_x, tip_y), 1)
    pygame.draw.circle(sprite, (255, 255, 255, alpha), (int(center), int(center)), max(1, radius // 6))
    if radius >= 8:
        # The trail sits above the crystal because the flake is falling downward.
        trail = (232, 240, 255, max(1, alpha // 4))
        trail_end = center - length - radius * 0.55
        pygame.draw.line(sprite, trail, (center, center - length * 0.15), (center, trail_end), 1)
        sprite = pygame.transform.box_blur(sprite, 1)
    return sprite.convert_alpha()


class SnowRenderer:
    """Cached flake sprites. The field does not know these surfaces exist."""

    def __init__(self, scale: float) -> None:
        rng = random.Random(1)
        safe_scale = max(0.35, scale)
        self.sprites: list[tuple[pygame.Surface, ...]] = []
        self._halves: list[tuple[tuple[float, float], ...]] = []
        self._batch: list[tuple[pygame.Surface, tuple[float, float]]] = []
        for spec in LAYERS:
            layer = []
            halves = []
            for _ in range(SPRITES_PER_LAYER):
                radius = max(1, int(round(rng.randint(spec.radius_min, spec.radius_max) * safe_scale)))
                alpha = rng.randint(spec.alpha_min, spec.alpha_max)
                sprite = _make_sprite(rng, radius, alpha)
                layer.append(sprite)
                halves.append((sprite.get_width() * 0.5, sprite.get_height() * 0.5))
            self.sprites.append(tuple(layer))
            self._halves.append(tuple(halves))

    def draw(self, screen: pygame.Surface, field: SnowField) -> None:
        """Draw far flakes first so nearer ones sit on top."""
        width, height = screen.get_size()
        batch = self._batch
        batch.clear()
        append = batch.append
        for index, flakes in enumerate(field.layers):
            sprites = self.sprites[index]
            halves = self._halves[index]
            for flake in flakes:
                half_w, half_h = halves[flake.sprite]
                flake_x = flake.x
                flake_y = flake.y
                if flake_x + half_w < 0 or flake_y + half_h < 0:
                    continue
                if flake_x - half_w > width or flake_y - half_h > height:
                    continue
                append((sprites[flake.sprite], (flake_x - half_w, flake_y - half_h)))
        if batch:
            screen.blits(batch, doreturn=False)
