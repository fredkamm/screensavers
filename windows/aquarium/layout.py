"""Display rectangles that share one fish simulation.

Coordinates are pixels of the screensaver window. The window covers the
virtual desktop, so a monitor that sits left of the primary display has a
small, non-negative x here even when Windows reports a negative position.
"""

from dataclasses import dataclass


SAND_FRACTION = 0.835


REFERENCE_WIDTH = 2560
REFERENCE_HEIGHT = 1440
REFERENCE_POPULATION = 26
MAX_POPULATION = 40


@dataclass(frozen=True)
class Region:
    """One monitor's rectangle in window pixels."""

    x: int
    y: int
    width: int
    height: int
    name: str = ""

    def contains(self, px: float, py: float) -> bool:
        """Return whether a point lies on this monitor."""
        return self.x <= px < self.x + self.width and self.y <= py < self.y + self.height

    def floor_y(self, sprite_height: float, source_size: tuple[int, int]) -> float:
        """Return the lowest sprite center that stays above this monitor's sand."""
        return self.y + sand_limit(self.width, self.height, sprite_height, source_size)


@dataclass(frozen=True)
class Water:
    """The combined area fish can cross, made of one or more monitors."""

    regions: tuple[Region, ...]

    @classmethod
    def single(cls, width: int, height: int) -> "Water":
        """Return the one-display layout used by preview and development."""
        return cls.from_rects(((0, 0, width, height),))

    @classmethod
    def from_rects(cls, rects: tuple | list) -> "Water":
        """Build a layout from window rectangles. Empty rectangles are dropped."""
        regions = tuple(
            region
            for region in (_region_from_item(item) for item in rects)
            if region.width > 0 and region.height > 0
        )
        if not regions:
            raise ValueError("At least one display is required.")
        return cls(regions)

    @property
    def left(self) -> float:
        return float(min(region.x for region in self.regions))

    @property
    def top(self) -> float:
        return float(min(region.y for region in self.regions))

    @property
    def right(self) -> float:
        return float(max(region.x + region.width for region in self.regions))

    @property
    def bottom(self) -> float:
        return float(max(region.y + region.height for region in self.regions))

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top

    def region_at(self, px: float, py: float) -> Region:
        """Return the monitor under a point, or the nearest one across a gap."""
        for region in self.regions:
            if region.contains(px, py):
                return region
        return min(self.regions, key=lambda region: _distance_squared(region, px, py))

    def regions_on_edge(self, edge: str) -> tuple[Region, ...]:
        """Return monitors that form the outer edge fish may enter through."""
        if edge == "left":
            found = tuple(region for region in self.regions if region.x <= self.left + 1)
        elif edge == "right":
            found = tuple(region for region in self.regions if region.x + region.width >= self.right - 1)
        else:
            found = tuple(region for region in self.regions if region.y <= self.top + 1)
        return found or self.regions

    def floor_at(self, px: float, py: float, sprite_height: float, source_size: tuple[int, int]) -> float:
        """Return the sand limit for whichever monitor is under this point."""
        return self.region_at(px, py).floor_y(sprite_height, source_size)

    def touches(self, center_x: float, center_y: float, half_w: float, half_h: float) -> bool:
        """Return whether any part of a sprite is on a monitor."""
        return self._overlaps(center_x, center_y, half_w, half_h)

    def outside_edge(
        self,
        center_x: float,
        center_y: float,
        half_w: float,
        half_h: float,
        direction_x: float,
        direction_y: float,
    ) -> str | None:
        """Return the outer edge a fish has left through.

        A seam, or a gap that still leads to another monitor, is not an edge.
        The uncovered corner beside a shorter monitor is.
        """
        if self._overlaps(center_x, center_y, half_w, half_h):
            return None
        if self._reaches_monitor(center_x, center_y, direction_x, direction_y):
            return None
        if center_y + half_h < self.top:
            return "top"
        if center_x + half_w < self.left:
            return "left"
        if center_x - half_w > self.right:
            return "right"
        if direction_y < -0.35:
            return "top"
        if direction_x < 0:
            return "left"
        return "right"

    def _overlaps(self, center_x: float, center_y: float, half_w: float, half_h: float) -> bool:
        left = center_x - half_w
        right = center_x + half_w
        top = center_y - half_h
        bottom = center_y + half_h
        for region in self.regions:
            if (
                right > region.x
                and left < region.x + region.width
                and bottom > region.y
                and top < region.y + region.height
            ):
                return True
        return False

    def _reaches_monitor(self, px: float, py: float, direction_x: float, direction_y: float) -> bool:
        """Return whether open water in this direction meets another monitor."""
        length = (direction_x ** 2 + direction_y ** 2) ** 0.5
        if length < 1e-6:
            return False
        step_x = direction_x / length * 8.0
        step_y = direction_y / length * 8.0
        span = max(self.width, self.height) + 32.0
        traveled = 0.0
        x, y = px, py
        while traveled < span:
            x += step_x
            y += step_y
            traveled += 8.0
            if x < self.left - 8 and step_x <= 0:
                return False
            if x > self.right + 8 and step_x >= 0:
                return False
            if y < self.top - 8 and step_y <= 0:
                return False
            if y > self.bottom + 8 and step_y >= 0:
                return False
            for region in self.regions:
                if region.contains(x, y):
                    return True
        return False


def mirrored_regions(regions: tuple[Region, ...] | list[Region]) -> tuple[bool, ...]:
    """Return which monitors show a mirrored reef, in the given list order.

    Displays are ordered from left to right, and from top to bottom when they
    share an x position. The first keeps the original picture. Each next one
    alternates, for any number of monitors.
    """
    order = sorted(range(len(regions)), key=lambda index: (regions[index].x, regions[index].y, regions[index].name))
    mirrored = [False] * len(regions)
    for place, index in enumerate(order):
        mirrored[index] = place % 2 == 1
    return tuple(mirrored)


def display_area(rects) -> int:
    """Return the pixel area of the monitors themselves, ignoring gaps between them."""
    return sum(region.width * region.height for region in Water.from_rects(rects).regions)


def population_for_area(area: int, base: int = REFERENCE_POPULATION) -> int:
    """Scale the reference school by total display area.

    One 2560×1440 display keeps the usual 26 fish. More area adds fish, up to
    the settings limit. The species limits can still stop the school sooner.
    """
    reference = REFERENCE_WIDTH * REFERENCE_HEIGHT
    if area <= 0 or reference <= 0 or base <= 0:
        return 0
    scaled = round(base * area / reference)
    return max(0, min(MAX_POPULATION, scaled))


def anchor_shift(previous: Water | None, current: Water) -> tuple[float, float]:
    """Return how far window coordinates moved for a monitor that is still attached.

    Matching by device name keeps fish on the same display when the virtual
    desktop origin changes. Without a shared name, positions stay put.
    """
    if previous is None:
        return 0.0, 0.0
    before = {region.name: region for region in previous.regions if region.name}
    for region in current.regions:
        old = before.get(region.name)
        if old is not None:
            return float(region.x - old.x), float(region.y - old.y)
    return 0.0, 0.0


def _region_from_item(item) -> Region:
    name = str(item[4]) if len(item) > 4 else ""
    return Region(int(item[0]), int(item[1]), int(item[2]), int(item[3]), name)


def sand_limit(width: int, height: int, sprite_height: float, source_size: tuple[int, int]) -> float:
    """Return the lowest sprite center above the sand, in a monitor's own pixels.

    The reef is scaled to cover the monitor and centered, which is the same
    placement the scenery uses.
    """
    source_width, source_height = source_size
    scale = max(width / source_width, height / source_height)
    scaled_height = source_height * scale
    offset = (height - scaled_height) / 2
    sand = offset + SAND_FRACTION * scaled_height
    limit = min(float(height), sand)
    return limit - sprite_height * 0.5


def _distance_squared(region: Region, px: float, py: float) -> float:
    nearest_x = min(max(px, region.x), region.x + region.width)
    nearest_y = min(max(py, region.y), region.y + region.height)
    return (px - nearest_x) ** 2 + (py - nearest_y) ** 2
