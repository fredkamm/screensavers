"""Snow on the ground and on the trees.

One snow surface is shared by the meadow and the tree bases it has reached.
The surface grows from the near ground toward the painted snowline, so the
bank takes on the artwork's drifts instead of a flat front. Wind and landed
flakes shift that line. Canopy snow stays off the bank, and nothing is drawn
above the surface.
"""

from dataclasses import dataclass
import math

import pygame

from resources import asset_directory, load_geometry
from weather import WeatherSnapshot, clamp, smoothstep


@dataclass
class DepositGrid:
    """A coarse copy of where flakes have crossed the snow line."""

    cols: int
    rows: int
    values: list[float]


def lerp_rgb(base: pygame.Surface, overlay: pygame.Surface, mask: pygame.Surface) -> pygame.Surface:
    """Blend overlay over base by a grayscale mask.

    A black mask leaves the base. A white mask leaves the overlay. Multiply
    and add keep the work in pygame's blit path instead of a Python pixel loop.
    """
    inverse = pygame.Surface(base.get_size())
    inverse.fill((255, 255, 255))
    inverse.blit(mask, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
    kept = base.copy()
    kept.blit(inverse, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    added = overlay.copy()
    added.blit(mask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    kept.blit(added, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    return kept


def scale_gray(mask: pygame.Surface, amount: float) -> pygame.Surface:
    """Return a copy of mask multiplied by amount, from 0 to 1."""
    scaled = mask.copy()
    level = int(round(clamp(amount, 0.0, 1.0) * 255))
    factor = pygame.Surface(mask.get_size())
    factor.fill((level, level, level))
    scaled.blit(factor, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return scaled


class Canvas:
    """Reusable plate buffers. Blending writes into these instead of allocating."""

    def __init__(self, size: tuple[int, int]) -> None:
        self.a = pygame.Surface(size)
        self.b = pygame.Surface(size)
        self.spare = pygame.Surface(size)
        self.inverse = pygame.Surface(size)
        self.added = pygame.Surface(size)
        self.weight = pygame.Surface(size)
        self.factor = pygame.Surface(size)

    def scale_mask(self, mask: pygame.Surface, amount: float) -> pygame.Surface:
        """Store mask * amount in the weight buffer and return it."""
        self.weight.blit(mask, (0, 0))
        level = int(round(clamp(amount, 0.0, 1.0) * 255))
        if level != 255:
            self.factor.fill((level, level, level))
            self.weight.blit(self.factor, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        return self.weight

    def lerp(self, base: pygame.Surface, overlay: pygame.Surface, mask: pygame.Surface) -> pygame.Surface:
        """Blend overlay over base by mask into the plate buffer that is not base."""
        dest = self.b if base is self.a else self.a
        self.inverse.fill((255, 255, 255))
        self.inverse.blit(mask, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        dest.blit(base, (0, 0))
        dest.blit(self.inverse, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        self.added.blit(overlay, (0, 0))
        self.added.blit(mask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        dest.blit(self.added, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        return dest

    def tint(self, plate: pygame.Surface, mask: pygame.Surface, amount: float, color: tuple[int, int, int]) -> pygame.Surface:
        """Multiply plate in place by a mask-shaped tint. Clouds stay visible."""
        if amount <= 0.004:
            return plate
        self.scale_mask(mask, amount)
        self.added.fill(color)
        self.added.blit(self.weight, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        self.inverse.fill((255, 255, 255))
        self.inverse.blit(self.weight, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        self.inverse.blit(self.added, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        plate.blit(self.inverse, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        return plate

    def grain(self, plate: pygame.Surface, texture: pygame.Surface, coverage: pygame.Surface) -> pygame.Surface:
        """Shade the snow with the texture, only where the ground is covered."""
        self.spare.blit(plate, (0, 0))
        self.spare.blit(texture, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        self.weight.blit(coverage, (0, 0))
        self.factor.fill((72, 72, 72))
        self.weight.blit(self.factor, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        return self.lerp(plate, self.spare, self.weight)


def heavy_depth(depth: float) -> float:
    """Return how far the deep snowpack has risen, behind the first cover."""
    return smoothstep(0.22, 1.0, depth)


def branch_amount(depth: float) -> float:
    """Return how much snow the evergreens are holding."""
    return smoothstep(0.04, 0.82, depth)


def branch_heavy_amount(depth: float) -> float:
    """Return how much of the branch snow has thickened into the heavy plate."""
    return smoothstep(0.30, 1.0, depth)


# Tree bases the bank may cover. They use the same surface as the meadow.
CONTACT_PX = 12


def _polyline(points: tuple[tuple[float, float], ...], x: float) -> float:
    if x <= points[0][0]:
        return points[0][1]
    if x >= points[-1][0]:
        return points[-1][1]
    for index in range(len(points) - 1):
        x0, y0 = points[index]
        x1, y1 = points[index + 1]
        if x0 <= x <= x1:
            span = 0.0 if x1 == x0 else (x - x0) / (x1 - x0)
            return y0 + (y1 - y0) * span
    return points[-1][1]


def _hash01(index: int, salt: float) -> float:
    value = math.sin(index * 12.9898 + salt) * 43758.5453
    return value - math.floor(value)


def _ground_columns(ground: pygame.Surface, segments: int, contact: int) -> tuple[list[int], list[int]]:
    """Return the far and near row of each terrain column.

    The far row includes the tree bases the bank is allowed to meet. A column
    with no meadow reports the plate height for both.
    """
    height = ground.get_height()
    narrow = pygame.transform.scale(ground, (segments, height))
    raw = pygame.image.tobytes(narrow, "RGB")
    tops: list[int] = []
    bottoms: list[int] = []
    for x in range(segments):
        top = None
        bottom = None
        for y in range(height):
            if raw[(y * segments + x) * 3] > 96:
                if top is None:
                    top = y
                bottom = y
        if top is None or bottom is None:
            tops.append(height)
            bottoms.append(height)
        else:
            tops.append(max(0, top - contact))
            bottoms.append(bottom)
    return tops, bottoms


def _smooth_rows(rows: list[float], radius: int = 2) -> list[float]:
    """Blend neighboring snow heights into connected drifts."""
    count = len(rows)
    smoothed: list[float] = []
    for index in range(count):
        total = 0.0
        weight = 0.0
        for offset in range(-radius, radius + 1):
            neighbor = min(count - 1, max(0, index + offset))
            strength = radius + 1 - abs(offset)
            total += rows[neighbor] * strength
            weight += strength
        smoothed.append(total / weight)
    return smoothed


def _paint_heights(mask: pygame.Surface, rows: list[float]) -> None:
    """Fill each column solidly at and below its snow surface.

    Nothing above that row is painted. A partial lip there would composite
    the finished bank over grass that is still uncovered.
    """
    width, height = mask.get_size()
    mask.fill((0, 0, 0))
    for x, row in enumerate(rows):
        start = int(round(row))
        if start >= height:
            continue
        if start < 0:
            start = 0
        pygame.draw.line(mask, (255, 255, 255), (x, start), (x, height - 1))


def _expand_rows(rows: list[float], width: int) -> list[float]:
    """Spread segment heights across the plate, blending only between columns."""
    last = len(rows) - 1
    if width <= 1 or last <= 0:
        return [rows[0]] * max(1, width)
    span = last / (width - 1)
    expanded: list[float] = []
    for x in range(width):
        pos = x * span
        index = int(pos)
        frac = pos - index
        nxt = last if index >= last else index + 1
        expanded.append(rows[index] * (1.0 - frac) + rows[nxt] * frac)
    return expanded


def _solid(ground: pygame.Surface) -> pygame.Surface:
    """Turn every non-black mask pixel white. The edge stays a hard cut."""
    solid = ground.copy()
    for _ in range(8):
        solid.blit(solid.copy(), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    return solid


def _off_meadow(ground: pygame.Surface) -> pygame.Surface:
    """White where the meadow mask is absent, so branch snow cannot cover it.

    ``inverse_set`` selects the pixels near black. The meadow itself stays
    black, including the soft edge, so a later plate cannot show through it.
    """
    opened = pygame.Surface(ground.get_size())
    pygame.transform.threshold(
        opened, ground, (0, 0, 0), (16, 16, 16), (255, 255, 255), 1, None, True
    )
    return opened


def _contact_band(ground: pygame.Surface, band: int) -> pygame.Surface:
    """White on the tree bases directly above the meadow, and nowhere else."""
    width, height = ground.get_size()
    raw = pygame.image.tobytes(ground, "RGB")
    mask = pygame.Surface((width, height))
    stride = width * 3
    for x in range(width):
        top = None
        for y in range(height):
            if raw[y * stride + x * 3] > 16:
                top = y
                break
        if top is None or top <= 0:
            continue
        start = max(0, top - band)
        if start < top:
            pygame.draw.line(mask, (255, 255, 255), (x, start), (x, top - 1))
    return mask


def _tile(texture: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    tiled = pygame.Surface(size)
    tile_width, tile_height = texture.get_size()
    y = 0
    while y < size[1]:
        x = 0
        while x < size[0]:
            tiled.blit(texture, (x, y))
            x += tile_width
        y += tile_height
    return tiled


class Composer:
    """Builds the landscape plate from depth, wind, and landed snow."""

    def __init__(self) -> None:
        root = asset_directory()
        self.initial = pygame.image.load(str(root / "backgrounds" / "landscape_initial.png")).convert()
        self.moderate = pygame.image.load(str(root / "backgrounds" / "landscape_moderate.png")).convert()
        self.heavy = pygame.image.load(str(root / "backgrounds" / "landscape_heavy.png")).convert()
        self.size = self.initial.get_size()
        ground = pygame.image.load(str(root / "masks" / "ground_mask.png")).convert()
        vegetation = pygame.image.load(str(root / "masks" / "vegetation_mask.png")).convert()
        self.sky = pygame.image.load(str(root / "masks" / "sky_mask.png")).convert()
        texture = pygame.image.load(str(root / "textures" / "snow_texture.png")).convert()
        # Atmosphere still wants a soft ground weight. The snow itself uses
        # the hard mask so the bank edge is not a translucent strip.
        self.ground = pygame.transform.box_blur(ground, 2)
        self.vegetation = vegetation
        self._ground_hard = _solid(ground)
        self._contact = _contact_band(ground, CONTACT_PX)
        self._off_meadow = _off_meadow(ground)
        canopy = pygame.Surface(self.size)
        canopy.fill((255, 255, 255))
        canopy.blit(self._contact, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        self._off_meadow.blit(canopy, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        self.segments = 72
        self._tops, self._bottoms = _ground_columns(ground, self.segments, CONTACT_PX)
        profiles = load_geometry()["profiles"]
        height = self.size[1]
        self._moderate_line = [
            _polyline(tuple((float(a), float(b)) for a, b in profiles["moderate"]), index / 71) * height
            for index in range(self.segments)
        ]
        self._heavy_line = [
            _polyline(tuple((float(a), float(b)) for a, b in profiles["heavy"]), index / 71) * height
            for index in range(self.segments)
        ]
        raw_starts = [0.02 + 0.20 * (0.65 * _hash01(index, 4.2) + 0.35 * _hash01(index // 3, 9.7)) for index in range(self.segments)]
        self._starts = _smooth_rows(raw_starts, 3)
        self._height_mask = pygame.Surface((self.size[0] // 2, self.size[1]))
        self.texture = _tile(texture, self.size)
        self.canvas = Canvas(self.size)
        self.light_mask = pygame.Surface(self.size)
        self.heavy_mask = pygame.Surface(self.size)
        self.branch_moderate = self._brighter(self.moderate)
        self.branch_heavy = self._brighter(self.heavy)
        self._phase: int | None = None
        self._snap: WeatherSnapshot | None = None
        self._grid: DepositGrid | None = None
        self._bias: pygame.Surface | None = None
        self._light: pygame.Surface | None = None
        self._heavy: pygame.Surface | None = None
        self._plate: pygame.Surface | None = None

    def ground_y(self, x_normal: float, depth: float) -> float:
        """Return the snowline in normalized image coordinates."""
        row = self._row_at(x_normal, depth, 0.0, 0.0, None, landing=True)
        return row / self.size[1]

    def ground_coverage(
        self,
        depth: float,
        wind_x: float,
        wind_strength: float,
        *,
        heavy: bool = False,
        deposit: DepositGrid | None = None,
    ) -> pygame.Surface:
        """Return the ground mask opened to this depth. Tests read this directly."""
        level_depth = heavy_depth(depth) if heavy else depth
        self._coverage(level_depth, wind_x, wind_strength, deposit, self.light_mask)
        return self.light_mask.copy()

    def compose(self, snap: WeatherSnapshot, deposit: DepositGrid | None) -> pygame.Surface:
        """Build a finished landscape plate before atmospheric grading."""
        self.begin(snap, deposit)
        for _ in range(8):
            plate = self.step()
            if plate is not None:
                return plate.copy()
        raise RuntimeError("Snowfall landscape plate did not finish building.")

    def begin(self, snap: WeatherSnapshot, deposit: DepositGrid | None) -> None:
        """Start a plate. step() does one slice of the work per call."""
        self._snap = snap
        self._grid = deposit
        self._phase = 0
        self._light = None
        self._heavy = None
        self._plate = None

    def busy(self) -> bool:
        return self._phase is not None

    def step(self) -> pygame.Surface | None:
        """Advance one slice. The finished plate is returned on the last slice."""
        phase = self._phase
        if phase is None or self._snap is None:
            return None
        snap = self._snap
        if phase == 0:
            self._light = self._coverage(
                snap.depth, snap.wind_direction, snap.wind_strength, self._grid, self.light_mask
            )
            self._phase = 1
            return None
        if phase == 1:
            self._heavy = self._coverage(
                heavy_depth(snap.depth),
                snap.wind_direction,
                snap.wind_strength,
                self._grid,
                self.heavy_mask,
            )
            self._phase = 2
            return None
        if phase == 2:
            self._plate = self.canvas.lerp(
                self.initial,
                self.moderate,
                self.canvas.scale_mask(self.branch_moderate, branch_amount(snap.depth)),
            )
            self._phase = 3
            return None
        if phase == 3:
            self._plate = self.canvas.lerp(
                self._plate,
                self.heavy,
                self.canvas.scale_mask(self.branch_heavy, branch_heavy_amount(snap.depth)),
            )
            self._phase = 4
            return None
        if phase == 4:
            self._plate = self.canvas.lerp(self._plate, self.moderate, self._light)
            self._phase = 5
            return None
        if phase == 5:
            self._plate = self.canvas.lerp(self._plate, self.heavy, self._heavy)
            self._phase = 6
            return None
        plate = self.canvas.grain(self._plate, self.texture, self._light)
        self._phase = None
        self._plate = None
        return plate

    def _brighter(self, stage: pygame.Surface) -> pygame.Surface:
        """Weight pixels that got brighter on the canopy only.

        The meadow and the tree bases are the bank. They are painted with the
        ground surface, so branch snow cannot draw a second edge there.
        """
        delta = stage.copy()
        delta.blit(self.initial, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        for _ in range(2):
            doubled = delta.copy()
            delta.blit(doubled, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        delta.blit(self.vegetation, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        delta.blit(self._off_meadow, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        return delta

    def _fills(
        self,
        level: float,
        wind_x: float,
        wind_strength: float,
        deposit: DepositGrid | None,
    ) -> list[float]:
        """Return how full each terrain column is, from 0 to 1."""
        level = clamp(level, 0.0, 1.0)
        if level <= 0.0:
            return [0.0] * self.segments
        if level >= 1.0:
            return [1.0] * self.segments
        landed = self._deposit_offset(deposit)
        last = max(1, self.segments - 1)
        wind_scale = smoothstep(0.05, 0.22, level)
        fills: list[float] = []
        for index, start in enumerate(self._starts):
            side = index / last * 2.0 - 1.0
            wind = wind_x * wind_strength * side * 0.18 * wind_scale
            base = 0.0 if level <= start else (level - start) / (1.0 - start)
            fills.append(clamp(base + wind + landed[index], 0.0, 1.0))
        return _smooth_rows(fills, 3)

    def _deposit_offset(self, deposit: DepositGrid | None) -> list[float]:
        """Spread landed snow across neighboring columns, as a small extra fill."""
        offsets = [0.0] * self.segments
        if deposit is None or deposit.cols <= 0:
            return offsets
        totals = [0.0] * self.segments
        counts = [0] * self.segments
        for index, cell in enumerate(deposit.values):
            column = index % deposit.cols
            segment = min(self.segments - 1, int(column * self.segments / deposit.cols))
            totals[segment] += cell
            counts[segment] += 1
        for index in range(self.segments):
            if counts[index] > 0:
                offsets[index] = min(0.14, totals[index] / counts[index] * 0.18)
        return _smooth_rows(offsets, 2)

    def _target_rows(self, level: float) -> list[float]:
        """Return the artwork snowline each column is growing toward."""
        mix = smoothstep(0.34, 1.0, level)
        return [
            moderate * (1.0 - mix) + heavy * mix
            for moderate, heavy in zip(self._moderate_line, self._heavy_line)
        ]

    def surface_rows(
        self,
        depth: float,
        wind_x: float,
        wind_strength: float,
        deposit: DepositGrid | None,
        *,
        landing: bool,
    ) -> list[float]:
        """Return the snow surface of each column, in plate pixels.

        The line grows from the near edge toward the painted snowline, then
        the last of the fill reaches the trees. Flakes with no snow yet meet
        the near edge of the ground.
        """
        height = float(self.size[1])
        fills = self._fills(depth, wind_x, wind_strength, deposit)
        targets = self._target_rows(depth)
        rows: list[float] = []
        for fill, top, bottom, target in zip(fills, self._tops, self._bottoms, targets):
            if bottom <= top:
                rows.append(height)
                continue
            if fill <= 0.001:
                rows.append(float(bottom) if landing else height)
                continue
            goal = min(bottom, max(float(top), target))
            if fill < 0.78:
                surface = bottom + (goal - bottom) * (fill / 0.78)
            else:
                rest = (fill - 0.78) / 0.22
                surface = goal + (top - goal) * rest
            rows.append(surface)
        return _smooth_rows(rows, 4)

    def _row_at(
        self,
        x_normal: float,
        depth: float,
        wind_x: float,
        wind_strength: float,
        deposit: DepositGrid | None,
        *,
        landing: bool,
    ) -> float:
        """Return the surface row in plate pixels for one normalized x."""
        rows = self.surface_rows(depth, wind_x, wind_strength, deposit, landing=landing)
        last = len(rows) - 1
        pos = clamp(x_normal, 0.0, 1.0) * last
        index = int(pos)
        frac = pos - index
        nxt = last if index >= last else index + 1
        return rows[index] * (1.0 - frac) + rows[nxt] * frac

    def _coverage(
        self,
        level: float,
        wind_x: float,
        wind_strength: float,
        deposit: DepositGrid | None,
        dest: pygame.Surface,
    ) -> pygame.Surface:
        """Paint one solid bank up to the shared snow surface.

        The meadow and the tree bases the surface has reached are the same
        mask. Nothing above that row is painted.
        """
        rows = self.surface_rows(level, wind_x, wind_strength, deposit, landing=False)
        _paint_heights(self._height_mask, _expand_rows(rows, self._height_mask.get_width()))
        pygame.transform.scale(self._height_mask, dest.get_size(), self.canvas.spare)
        opened = self.canvas.weight
        opened.blit(self.canvas.spare, (0, 0))
        dest.blit(self.canvas.spare, (0, 0))
        dest.blit(self._ground_hard, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        opened.blit(self._contact, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        dest.blit(opened, (0, 0), special_flags=pygame.BLEND_RGB_MAX)
        return dest
