"""Weather clock for Snowfall.

The storm is a set of smooth curves of elapsed time. Nothing here snaps to a
named stage. After the snowpack reaches its cap the sky keeps changing and
the flakes keep falling.
"""

from dataclasses import dataclass
import math

from constants import ACCUMULATION_DONE, BONUS_CAP, BONUS_SCALE, LANDING_RATE, MAX_DEPTH, REFERENCE_WIDTH


def clamp(value: float, low: float, high: float) -> float:
    """Return value limited to the inclusive range."""
    if value < low:
        return low
    if value > high:
        return high
    return value


def smoothstep(edge0: float, edge1: float, value: float) -> float:
    """Interpolate from 0 to 1 with zero slope at both ends."""
    if edge1 == edge0:
        return 1.0 if value >= edge1 else 0.0
    span = (value - edge0) / (edge1 - edge0)
    if span <= 0.0:
        return 0.0
    if span >= 1.0:
        return 1.0
    return span * span * (3.0 - 2.0 * span)


# Monotone samples of snowpack depth. Hermite slopes are chosen so the curve
# passes through every sample and does not reverse between them.
_DEPTH_TIMES = (0.0, 10.0, 30.0, 60.0, 120.0, ACCUMULATION_DONE)
_DEPTH_VALUES = (0.0, 0.012, 0.07, 0.28, 0.56, 1.0)


def _depth_tangents() -> tuple[float, ...]:
    """Return Fritsch-Carlson slopes for the depth samples."""
    times = _DEPTH_TIMES
    values = _DEPTH_VALUES
    count = len(times)
    slopes = [(values[i + 1] - values[i]) / (times[i + 1] - times[i]) for i in range(count - 1)]
    tangents = [0.0] * count
    tangents[0] = slopes[0]
    tangents[-1] = slopes[-1]
    for index in range(1, count - 1):
        if slopes[index - 1] * slopes[index] <= 0.0:
            tangents[index] = 0.0
        else:
            tangents[index] = (slopes[index - 1] + slopes[index]) / 2.0
    for index, slope in enumerate(slopes):
        if abs(slope) < 1e-12:
            tangents[index] = 0.0
            tangents[index + 1] = 0.0
            continue
        alpha = tangents[index] / slope
        beta = tangents[index + 1] / slope
        magnitude = alpha * alpha + beta * beta
        if magnitude > 9.0:
            scale = 3.0 / math.sqrt(magnitude)
            tangents[index] = scale * alpha * slope
            tangents[index + 1] = scale * beta * slope
    return tuple(tangents)


_DEPTH_TANGENTS = _depth_tangents()


def scheduled_depth(elapsed: float) -> float:
    """Return snowpack depth at elapsed seconds, from 0 to 1.

    The pack is still thin at the first flakes, visible across the meadow
    by a minute, and full at five minutes. Later times stay at the cap.
    """
    if elapsed <= 0.0:
        return 0.0
    if elapsed >= ACCUMULATION_DONE:
        return MAX_DEPTH
    times = _DEPTH_TIMES
    values = _DEPTH_VALUES
    tangents = _DEPTH_TANGENTS
    index = 0
    while index < len(times) - 2 and elapsed > times[index + 1]:
        index += 1
    span = times[index + 1] - times[index]
    u = (elapsed - times[index]) / span
    u2 = u * u
    u3 = u2 * u
    depth = (
        values[index] * (2.0 * u3 - 3.0 * u2 + 1.0)
        + tangents[index] * span * (u3 - 2.0 * u2 + u)
        + values[index + 1] * (-2.0 * u3 + 3.0 * u2)
        + tangents[index + 1] * span * (u3 - u2)
    )
    return clamp(depth, 0.0, MAX_DEPTH)


def snowfall_intensity(elapsed: float) -> float:
    """Return precipitation strength from 0 to 1.

    The first minute stays a light fall. The storm then thickens, and the
    last two minutes are the dense part of the blizzard. After five minutes
    it keeps its strength and breathes between a heavy snow and a slightly
    lighter one.
    """
    if elapsed <= 0.0:
        return 0.0
    rise = (
        0.04 * smoothstep(4.0, 22.0, elapsed)
        + 0.10 * smoothstep(16.0, 48.0, elapsed)
        + 0.28 * smoothstep(36.0, 78.0, elapsed)
        + 0.28 * smoothstep(70.0, 140.0, elapsed)
        + 0.22 * smoothstep(120.0, 210.0, elapsed)
        + 0.14 * smoothstep(180.0, 280.0, elapsed)
    )
    if elapsed <= ACCUMULATION_DONE:
        return clamp(rise, 0.0, 1.0)
    flutter = 0.74 + 0.26 * (
        0.5
        + 0.5
        * math.sin(elapsed * 0.047)
        * (0.70 + 0.30 * math.sin(elapsed * 0.019 + 0.6))
    )
    mix = smoothstep(ACCUMULATION_DONE, ACCUMULATION_DONE + 40.0, elapsed)
    return clamp(rise * (1.0 - mix) + flutter * mix, 0.0, 1.0)


def wind_direction(elapsed: float) -> float:
    """Return horizontal wind from -1 (toward the left) to 1."""
    return clamp(
        math.sin(elapsed * 0.041) * 0.62 + math.sin(elapsed * 0.013 + 1.1) * 0.38,
        -1.0,
        1.0,
    )


def wind_strength(elapsed: float) -> float:
    """Return sustained wind from a light drift to a blizzard wind."""
    strength = 0.04 + 0.22 * smoothstep(40.0, 140.0, elapsed) + 0.74 * smoothstep(130.0, 270.0, elapsed)
    if elapsed > ACCUMULATION_DONE:
        strength += 0.04 * math.sin(elapsed * 0.05)
    return clamp(strength, 0.0, 1.0)


def gust_strength(elapsed: float) -> float:
    """Return a gust pulse. Early gusts are small. The blizzard gusts hard."""
    pulse = max(0.0, math.sin(elapsed * 0.27 + 0.4)) ** 6
    second = max(0.0, math.sin(elapsed * 0.11 + 1.7)) ** 8
    amplitude = 0.06 + 0.94 * smoothstep(50.0, 240.0, elapsed)
    return clamp((0.72 * pulse + 0.28 * second) * amplitude, 0.0, 1.0)


def fall_factor(elapsed: float) -> float:
    """Return how fast flakes fall, relative to their layer's calm speed.

    The opening is a slow drift. Fall speed rises with the storm and stays
    under twice the calm speed, so the far, mid, and near layers keep their order.
    """
    factor = 0.55 + 0.40 * smoothstep(12.0, 100.0, elapsed) + 0.70 * smoothstep(90.0, 260.0, elapsed)
    return clamp(factor, 0.5, 1.75)


def sky_darkness(elapsed: float) -> float:
    """Return how far the open sky has moved from blue hour toward midnight."""
    darkness = (
        0.18 * smoothstep(12.0, 70.0, elapsed)
        + 0.50 * smoothstep(55.0, 190.0, elapsed)
        + 0.32 * smoothstep(150.0, 300.0, elapsed)
    )
    if elapsed > ACCUMULATION_DONE:
        darkness += 0.02 * math.sin(elapsed * 0.037)
    return clamp(darkness, 0.0, 1.0)


def horizon_glow(elapsed: float) -> float:
    """Return remaining warm light on the horizon, 1 at the opening frame."""
    faded = 0.78 * smoothstep(25.0, 160.0, elapsed) + 0.14 * smoothstep(140.0, 280.0, elapsed)
    return clamp(1.0 - faded, 0.08, 1.0)


def haze_amount(elapsed: float) -> float:
    """Return veiling haze driven by the storm, not a separate timer."""
    haze = 0.95 * smoothstep(50.0, 270.0, elapsed)
    if elapsed > ACCUMULATION_DONE:
        haze += 0.03 * math.sin(elapsed * 0.031 + 0.8)
    return clamp(haze, 0.0, 1.0)


def distant_fade(elapsed: float) -> float:
    """Return how much the far ridges sink into the storm."""
    return clamp(0.95 * smoothstep(40.0, 260.0, elapsed), 0.0, 1.0)


def expected_landings(elapsed: float, dt: float, width: int) -> float:
    """Return how many snowline crossings this step would have at this intensity."""
    if dt <= 0.0 or width <= 0:
        return 0.0
    width_scale = width / REFERENCE_WIDTH
    return snowfall_intensity(elapsed) * dt * width_scale * LANDING_RATE


@dataclass(frozen=True)
class WeatherSnapshot:
    """The drivers the simulation and the renderer share for one step."""

    elapsed: float
    depth: float
    intensity: float
    wind_direction: float
    wind_strength: float
    gust: float
    sky_darkness: float
    horizon_glow: float
    haze: float
    distant_fade: float


class WeatherState:
    """Elapsed storm time and the snowpack depth that follows from it.

    The pack stays empty until a flake has landed. After that, depth follows
    the five-minute curve, plus a small bonus when flakes cross the snow line
    faster than the intensity curve expected. Seeking into the storm counts
    as that history. Depth never exceeds the cap and it does not fall back
    when a gust passes.
    """

    def __init__(self) -> None:
        self.elapsed = 0.0
        self.depth = 0.0
        self.bonus = 0.0
        self.receiving = False

    def seek(self, elapsed: float) -> None:
        """Jump the clock without replaying the frames in between."""
        self.elapsed = max(0.0, elapsed)
        self.bonus = 0.0
        self.receiving = self.elapsed > 0.0
        self.depth = scheduled_depth(self.elapsed) if self.receiving else 0.0

    def advance(self, dt: float, *, landed: int = 0, width: int = REFERENCE_WIDTH) -> None:
        """Move the clock forward by dt seconds."""
        if dt <= 0.0:
            return
        remaining = dt
        first = True
        while remaining > 1e-9:
            step = min(1.0, remaining)
            self._advance_once(step, landed if first else 0, width)
            first = False
            remaining -= step

    def snapshot(self) -> WeatherSnapshot:
        """Read every driver at the current elapsed time."""
        elapsed = self.elapsed
        return WeatherSnapshot(
            elapsed=elapsed,
            depth=self.depth,
            intensity=snowfall_intensity(elapsed),
            wind_direction=wind_direction(elapsed),
            wind_strength=wind_strength(elapsed),
            gust=gust_strength(elapsed),
            sky_darkness=sky_darkness(elapsed),
            horizon_glow=horizon_glow(elapsed),
            haze=haze_amount(elapsed),
            distant_fade=distant_fade(elapsed),
        )

    def _advance_once(self, dt: float, landed: int, width: int) -> None:
        self.elapsed += dt
        if landed > 0:
            self.receiving = True
            extra = max(0.0, landed - expected_landings(self.elapsed, dt, width))
            self.bonus = min(BONUS_CAP, self.bonus + extra * BONUS_SCALE)
        if not self.receiving:
            self.depth = 0.0
            return
        scheduled = scheduled_depth(self.elapsed)
        self.depth = min(MAX_DEPTH, max(self.depth, scheduled + self.bonus))
