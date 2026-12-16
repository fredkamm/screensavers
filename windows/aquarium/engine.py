"""Aquarium scene. The Windows host owns the window and the input policy."""

import random

import pygame

from bubbles import BubbleSystem
from fish import LAYER_SIZE, LAYER_SPEED, Fish
from layout import Region, Water, anchor_shift, display_area, mirrored_regions, population_for_area
from scenery import Scenery
from settings import DEFAULT_FRAME_RATE, AquariumSettings, read_settings
from species import SPECIES
from stage import world_scale

BACKGROUND = (0, 0, 0)
SOFT_CAP = 4
MIN_SCALE = 0.9
MAX_SCALE = 1.1


class _Pane:
    """The reef and bubbles that belong to one monitor."""

    def __init__(self, region: Region, scenery: Scenery, bubbles: BubbleSystem) -> None:
        self.region = region
        self.scenery = scenery
        self.bubbles = bubbles


class AquariumApp:
    """The finished tank, driven by saved settings when none are supplied."""

    def __init__(
        self,
        settings: AquariumSettings | None = None,
        regions: tuple | list | None = None,
        scale_height: int | None = None,
        scale_population: bool = False,
    ) -> None:
        self._settings = settings
        self._regions = regions
        self._scale_height = scale_height
        self._scale_population = scale_population
        self._chosen: AquariumSettings | None = None
        self._water: Water | None = None
        self._layout_key: tuple | None = None
        self.school: list[Fish] = []
        self.panes: list[_Pane] = []
        self.frame_rate = DEFAULT_FRAME_RATE

    def start(self, screen: pygame.Surface) -> None:
        """Build one shared school and a reef for every monitor."""
        settings, locked = self._resolve_settings()
        width, height = screen.get_size()
        rects = self._regions or ((0, 0, width, height),)
        self._install(rects, self._scale_height or height, settings, locked, build_school=True)

    def refresh(self, rects, scale_height: int | None = None) -> bool:
        """Swap reefs when displays are added, removed, or moved.

        An empty list keeps the current aquarium. Fish stay in the school and
        slide with a monitor that is still attached.
        """
        if self._chosen is None:
            return False
        try:
            water = Water.from_rects(rects)
        except ValueError:
            return False
        key = _layout_key(water)
        if key == self._layout_key:
            return False
        shift_x, shift_y = anchor_shift(self._water, water)
        for fish in self.school:
            fish.position.x += shift_x
            fish.position.y += shift_y
            fish.target.x += shift_x
            fish.target.y += shift_y
            fish.water = water
            fish.screen_width = water.width
            fish.screen_height = water.height
        self._water = water
        self._layout_key = key
        if scale_height is not None:
            self._scale_height = scale_height
        self.panes = _reuse_panes(self.panes, water, self._chosen)
        return True

    def update(self, dt: float) -> None:
        """Advance the shared school and each monitor's bubbles."""
        for fish in self.school:
            fish.update(dt, self.school)
        for pane in self.panes:
            pane.bubbles.update(dt)

    def draw(self, screen: pygame.Surface) -> None:
        """Draw each reef, then bubbles and fish in the usual depth order."""
        if not self.panes:
            return
        _clear_uncovered(screen, self.panes)
        for pane in self.panes:
            view = _monitor_view(screen, pane.region)
            if view is not None:
                pane.scenery.draw(view)
        ordered = sorted(self.school, key=lambda fish: (fish.layer, fish.position.y))
        for layer in range(3):
            if layer < 2:
                for pane in self.panes:
                    view = _monitor_view(screen, pane.region)
                    if view is not None:
                        pane.bubbles.draw(view, layer)
            for fish in ordered:
                if fish.layer == layer:
                    fish.draw(screen)

    def stop(self) -> None:
        """Drop scene references. The host closes pygame."""
        self.school = []
        self.panes = []
        self._water = None
        self._layout_key = None

    def _resolve_settings(self) -> tuple[AquariumSettings, bool]:
        if self._settings is not None:
            return self._settings, True
        return read_settings()

    def _install(self, rects, scale_height: int, settings: AquariumSettings, locked: bool, *, build_school: bool) -> None:
        water = Water.from_rects(rects)
        population = settings.population
        if self._scale_population and not locked:
            population = population_for_area(display_area(rects), settings.population)
        chosen = AquariumSettings(
            population=population,
            speed=settings.speed,
            bubble_density=settings.bubble_density,
            scenery=settings.scenery,
            species=dict(settings.species),
            frame_rate=settings.frame_rate,
        )
        self.frame_rate = chosen.frame_rate
        self._chosen = chosen
        self._water = water
        self._layout_key = _layout_key(water)
        self._scale_height = scale_height
        if build_school:
            self.school = create_school(water, chosen, scale_height)
        self.panes = [
            _make_pane(region, chosen, mirrored)
            for region, mirrored in zip(water.regions, mirrored_regions(water.regions), strict=True)
        ]


def create_school(water: Water, settings: AquariumSettings | None = None, scale_height: int | None = None) -> list[Fish]:
    """Create a varied school for the combined displays.

    One of every enabled species comes first, so each chosen kind can appear.
    Further fish are drawn at random from species that are still under their limit.
    Fish sizes follow scale_height, which is the primary monitor for a screensaver
    and the only screen for preview and development.
    """
    chosen = settings if settings is not None else AquariumSettings()
    enabled = [species for species in SPECIES if chosen.species.get(species.name, False)]
    roster = _fill_roster(enabled, chosen.population)
    random.shuffle(roster)

    scale = world_scale(scale_height if scale_height is not None else int(water.height))
    school: list[Fish] = []
    for index, species in enumerate(roster):
        layer = index % 3
        speed = (
            random.uniform(species.min_speed, species.max_speed)
            * LAYER_SPEED[layer]
            * scale
            * chosen.speed
        )
        direction = random.choice((-1, 1))
        size = random.uniform(MIN_SCALE, MAX_SCALE) * LAYER_SIZE[layer] * scale
        school.append(
            Fish(
                species,
                pygame.Vector2(
                    random.uniform(water.left, water.right),
                    random.uniform(
                        water.top + water.height * species.depth_min,
                        water.top + water.height * species.depth_max,
                    ),
                ),
                pygame.Vector2(speed * direction, 0),
                int(water.width),
                int(water.height),
                size,
                layer,
                water=water,
            )
        )
    return school


class DisplayWatch:
    """Ask Windows for the display list about once a second and apply changes."""

    def __init__(self, app: AquariumApp, poll, interval: float = 1.0) -> None:
        self.app = app
        self.poll = poll
        self.interval = interval
        self._elapsed = 0.0

    def start(self, screen: pygame.Surface) -> None:
        self.app.start(screen)

    def update(self, dt: float) -> None:
        self._elapsed += dt
        if self._elapsed >= self.interval:
            self._elapsed = 0.0
            self._sync()
        self.app.update(dt)

    @property
    def frame_rate(self) -> int:
        """Return the aquarium's saved frame rate once the scene has started."""
        return getattr(self.app, "frame_rate", DEFAULT_FRAME_RATE)

    def draw(self, screen: pygame.Surface) -> None:
        self.app.draw(pygame.display.get_surface() or screen)

    def stop(self) -> None:
        self.app.stop()

    def _sync(self) -> None:
        try:
            layout = self.poll()
        except Exception:
            return
        if not layout:
            return
        regions, scale_height = layout
        self.app.refresh(regions, scale_height)


def _layout_key(water: Water) -> tuple:
    return tuple(
        sorted((region.name, region.x, region.y, region.width, region.height) for region in water.regions)
    )


def _make_pane(region: Region, settings: AquariumSettings, mirrored: bool = False) -> _Pane:
    scenery = Scenery(region.width, region.height, enabled=settings.scenery, mirrored=mirrored)
    bubbles = BubbleSystem(
        region.width,
        region.height,
        enabled=True,
        scenery=scenery,
        density=settings.bubble_density,
    )
    return _Pane(region, scenery, bubbles)


def _reuse_panes(panes: list[_Pane], water: Water, settings: AquariumSettings) -> list[_Pane]:
    """Keep a monitor's reef and bubbles when that display is still the same size."""
    by_name = {pane.region.name: pane for pane in panes if pane.region.name}
    flags = mirrored_regions(water.regions)
    reused: list[_Pane] = []
    for region, mirrored in zip(water.regions, flags, strict=True):
        pane = by_name.get(region.name) if region.name else None
        same_picture = pane is not None and pane.scenery.mirrored == mirrored
        if same_picture and pane.region.width == region.width and pane.region.height == region.height:
            pane.region = region
            reused.append(pane)
        else:
            reused.append(_make_pane(region, settings, mirrored))
    return reused


def _clear_uncovered(screen: pygame.Surface, panes: list[_Pane]) -> None:
    """Paint black only where a reef will not cover the window.

    A cached cover-scaled reef already paints its monitor. Gaps between
    monitors, and monitors with scenery turned off, stay black.
    """
    width, height = screen.get_size()
    pending = [(0, 0, width, height)]
    for pane in panes:
        if not pane.scenery.covers_screen():
            continue
        view = _monitor_bounds(width, height, pane.region)
        if view is None:
            continue
        pending = _subtract_rect(pending, view)
    for rect in pending:
        screen.fill(BACKGROUND, rect)


def _monitor_bounds(width: int, height: int, region: Region) -> tuple[int, int, int, int] | None:
    x = max(0, region.x)
    y = max(0, region.y)
    view_width = min(region.width - (x - region.x), width - x)
    view_height = min(region.height - (y - region.y), height - y)
    if view_width <= 0 or view_height <= 0:
        return None
    return x, y, view_width, view_height


def _subtract_rect(
    rects: list[tuple[int, int, int, int]],
    hole: tuple[int, int, int, int],
) -> list[tuple[int, int, int, int]]:
    """Remove one rectangle from each rectangle, keeping the visible remainder."""
    hx, hy, hw, hh = hole
    remaining: list[tuple[int, int, int, int]] = []
    for x, y, w, h in rects:
        if hw <= 0 or hh <= 0 or hx >= x + w or hy >= y + h or hx + hw <= x or hy + hh <= y:
            remaining.append((x, y, w, h))
            continue
        if hx > x:
            remaining.append((x, y, hx - x, h))
        right = x + w
        hole_right = hx + hw
        if hole_right < right:
            remaining.append((hole_right, y, right - hole_right, h))
        overlap_left = max(x, hx)
        overlap_right = min(right, hole_right)
        overlap_width = overlap_right - overlap_left
        if hy > y and overlap_width > 0:
            remaining.append((overlap_left, y, overlap_width, hy - y))
        bottom = y + h
        hole_bottom = hy + hh
        if hole_bottom < bottom and overlap_width > 0:
            remaining.append((overlap_left, hole_bottom, overlap_width, bottom - hole_bottom))
    return remaining


def _monitor_view(screen: pygame.Surface, region: Region) -> pygame.Surface | None:
    """Return the portion of the window that belongs to one monitor."""
    width, height = screen.get_size()
    x = max(0, region.x)
    y = max(0, region.y)
    view_width = min(region.width - (x - region.x), width - x)
    view_height = min(region.height - (y - region.y), height - y)
    if view_width <= 0 or view_height <= 0:
        return None
    return screen.subsurface((x, y, view_width, view_height))


def _fill_roster(enabled: list, population: int) -> list:
    """Pick which species appear, honoring each species limit."""
    counts = {species: 0 for species in enabled}
    roster = []
    order = list(enabled)
    random.shuffle(order)
    for species in order:
        if len(roster) >= population:
            break
        roster.append(species)
        counts[species] += 1
    while len(roster) < population:
        eligible = [
            species
            for species in enabled
            if counts[species] < (species.max_count if species.max_count is not None else SOFT_CAP)
        ]
        if not eligible:
            break
        species = random.choice(eligible)
        roster.append(species)
        counts[species] += 1
    return roster


def escape_should_stop(_dt: float, events: list[pygame.event.Event]) -> bool:
    """Close the development view on Escape or when its window is closed."""
    return any(
        event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE)
        for event in events
    )
