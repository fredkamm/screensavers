"""Simulated desktops with one, two, three, four, and six monitors."""

import sys
import unittest
from pathlib import Path

WINDOWS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WINDOWS))
sys.path.insert(0, str(WINDOWS / "aquarium"))

import pygame

from bubbles import BubbleSystem
from engine import AquariumApp, DisplayWatch, _fill_roster
from fish import Fish
from host.display import window_regions
from host.win32 import Monitor
from layout import REFERENCE_POPULATION, Region, Water, anchor_shift, display_area, mirrored_regions, population_for_area
from scenery import Scenery
from settings import AquariumSettings
from species import SPECIES, YELLOW_TANG

SOURCE = (1672, 941)


def _monitor(name: str, left: int, top: int, width: int, height: int, dpi: int) -> Monitor:
    return Monitor(left, top, width, height, primary=name == "primary", dpi_x=dpi, dpi_y=dpi, name=name)


def _normalize(monitors: list[Monitor]) -> tuple:
    left = min(monitor.left for monitor in monitors)
    top = min(monitor.top for monitor in monitors)
    width = max(monitor.left + monitor.width for monitor in monitors) - left
    height = max(monitor.top + monitor.height for monitor in monitors) - top
    origin = Monitor(left, top, width, height, primary=True)
    return window_regions(monitors, origin)


ONE = ((0, 0, 2560, 1440, "primary"),)

TWO = _normalize(
    [
        _monitor("left", -1920, 0, 1920, 1080, 96),
        _monitor("primary", 0, 0, 2560, 1440, 144),
    ]
)

THREE = (
    (0, 0, 1600, 900, "top"),
    (0, 900, 1920, 1080, "middle"),
    (40, 1980, 1280, 800, "bottom"),
)

FOUR = (
    (0, 0, 400, 300, "a"),
    (480, 0, 640, 360, "b"),
    (0, 360, 400, 300, "c"),
    (500, 420, 500, 280, "d"),
)

SIX = _normalize(
    [
        _monitor("a", -800, -400, 800, 600, 96),
        _monitor("b", 0, -360, 1280, 720, 120),
        _monitor("c", 1400, -400, 900, 700, 144),
        _monitor("d", -800, 280, 800, 500, 96),
        _monitor("e", 40, 400, 1100, 600, 96),
        _monitor("f", 1300, 360, 700, 500, 192),
    ]
)


class ArrangementTest(unittest.TestCase):
    def test_layouts_cover_one_through_six_monitors(self) -> None:
        cases = {
            1: ONE,
            2: TWO,
            3: THREE,
            4: FOUR,
            6: SIX,
        }
        for count, rects in cases.items():
            with self.subTest(monitors=count):
                water = Water.from_rects(rects)
                self.assertEqual(len(water.regions), count)
                self.assertGreaterEqual(water.left, 0)
                self.assertGreaterEqual(water.top, 0)
                self.assertEqual(len({region.name for region in water.regions}), count)
                self.assertGreater(population_for_area(display_area(rects)), 0)

    def test_reference_display_keeps_the_usual_school(self) -> None:
        self.assertEqual(population_for_area(display_area(ONE)), REFERENCE_POPULATION)
        self.assertEqual(population_for_area(2560 * 1440 * 2), 40)
        self.assertEqual(population_for_area(2560 * 1440 * 6), 40)

    def test_species_limits_stop_a_large_school(self) -> None:
        roster = _fill_roster(list(SPECIES), population_for_area(2560 * 1440 * 6))
        limits = {species: species.max_count if species.max_count is not None else 4 for species in SPECIES}
        self.assertEqual(len(roster), sum(limits.values()))
        for species, limit in limits.items():
            self.assertLessEqual(roster.count(species), limit)
            self.assertGreaterEqual(roster.count(species), 1)

    def test_two_monitors_keep_their_pixels_and_a_side_seam(self) -> None:
        water = Water.from_rects(TWO)
        self.assertEqual(sorted((region.width, region.height) for region in water.regions), [(1920, 1080), (2560, 1440)])
        self.assertIsNone(water.outside_edge(1920, 200, 20, 10, 1, 0))
        self.assertEqual(water.outside_edge(-30, 200, 10, 10, -1, 0), "left")
        self.assertNotEqual(
            round(water.floor_at(20, 20, 20, SOURCE)),
            round(water.floor_at(water.right - 20, 20, 20, SOURCE)),
        )

    def test_three_stacked_monitors_have_an_open_horizontal_seam(self) -> None:
        water = Water.from_rects(THREE)
        self.assertIsNone(water.outside_edge(200, 900, 12, 12, 0, 1))
        self.assertIsNone(water.outside_edge(200, -20, 8, 8, 0, 1))
        self.assertEqual(water.outside_edge(200, -20, 8, 8, 0, -1), "top")
        self.assertEqual(len(water.regions_on_edge("top")), 1)

    def test_four_and_six_monitor_gaps_are_not_walls(self) -> None:
        four = Water.from_rects(FOUR)
        self.assertIsNone(four.outside_edge(440, 100, 10, 10, 1, 0))
        self.assertEqual(four.outside_edge(four.right + 30, 100, 8, 8, 1, 0), "right")
        six = Water.from_rects(SIX)
        self.assertEqual(len(six.regions), 6)
        self.assertTrue(all(region.x >= 0 and region.y >= 0 for region in six.regions))
        self.assertTrue(_has_open_crossing(four))
        self.assertTrue(_has_open_crossing(six))

    def test_reefs_alternate_by_desktop_position(self) -> None:
        self.assertEqual(mirrored_regions((Region(0, 0, 10, 10, "only"),)), (False,))
        sideways = (
            Region(500, 0, 100, 80, "right"),
            Region(0, 10, 100, 80, "left"),
            Region(250, 0, 100, 80, "middle"),
        )
        self.assertEqual(mirrored_regions(sideways), (False, False, True))
        listed_backwards = (Region(400, 0, 80, 60, "right"), Region(0, 0, 80, 60, "left"))
        self.assertEqual(mirrored_regions(listed_backwards), (True, False))
        stacked = (
            Region(0, 200, 10, 10, "lower"),
            Region(0, 0, 10, 10, "upper"),
            Region(0, 400, 10, 10, "lowest"),
        )
        self.assertEqual(mirrored_regions(stacked), (True, False, False))
        six = tuple(Region(index * 100, 0, 80, 60, str(index)) for index in range(6))
        flags = mirrored_regions(six)
        self.assertEqual(flags, (False, True, False, True, False, True))

    def test_disconnecting_a_monitor_moves_fish_with_a_survivor(self) -> None:
        before = Water.from_rects(FOUR)
        after = Water.from_rects(
            (
                (20, 0, 400, 300, "a"),
                (480, 0, 640, 360, "b"),
                (500, 420, 500, 280, "d"),
            )
        )
        self.assertEqual(anchor_shift(before, after), (20.0, 0.0))
        self.assertEqual(anchor_shift(before, before), (0.0, 0.0))


class ArrangementRuntimeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1, 1), pygame.HIDDEN)

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_each_count_gets_its_own_reef_and_bubbles(self) -> None:
        for count, rects in (
            (1, ((0, 0, 64, 48, "one"),)),
            (2, ((0, 0, 64, 48, "a"), (64, 0, 80, 40, "b"))),
            (3, ((0, 0, 48, 36, "a"), (0, 36, 48, 36, "b"), (0, 72, 40, 30, "c"))),
            (4, ((0, 0, 40, 30, "a"), (48, 0, 40, 30, "b"), (0, 36, 40, 30, "c"), (52, 40, 36, 28, "d"))),
            (6, _small_six()),
        ):
            with self.subTest(monitors=count):
                bounds = _bounds(rects)
                screen = pygame.Surface(bounds)
                app = AquariumApp(AquariumSettings(population=0), regions=rects)
                app.start(screen)
                self.assertEqual(len(app.panes), count)
                self.assertEqual(len({id(pane.scenery) for pane in app.panes}), count)
                self.assertEqual(len({id(pane.bubbles) for pane in app.panes}), count)
                app.draw(screen)
                app.stop()

    def test_a_saved_population_is_not_scaled(self) -> None:
        screen = pygame.Surface(_bounds(_small_six()))
        app = AquariumApp(AquariumSettings(population=7), regions=_small_six(), scale_population=True)
        app.start(screen)
        self.assertEqual(len(app.school), 7)
        app.stop()

    def test_an_unsaved_population_grows_with_area_until_the_species_cap(self) -> None:
        app = AquariumApp(scale_population=True)
        app._install(ONE, 1440, AquariumSettings(), False, build_school=False)
        self.assertEqual(app._chosen.population, 26)
        wide = ((0, 0, 2560, 1440, "a"), (2560, 0, 2560, 1440, "b"))
        self.assertEqual(population_for_area(display_area(wide)), 40)

    def test_refresh_drops_a_monitor_and_ignores_an_empty_list(self) -> None:
        screen = pygame.Surface(_bounds(FOUR))
        app = AquariumApp(AquariumSettings(population=0), regions=FOUR)
        app.start(screen)
        kept = app.panes[0].scenery
        fish = app.school
        self.assertEqual(fish, [])
        from fish import Fish
        from species import YELLOW_TANG

        swimmer = Fish(YELLOW_TANG, pygame.Vector2(30, 40), pygame.Vector2(20, 0), 100, 100, scale=0.4, water=app._water)
        swimmer.offscreen_time = 0
        swimmer.position.update(30, 40)
        swimmer.target.update(30, 40)
        app.school.append(swimmer)
        moved = (
            (20, 0, 400, 300, "a"),
            (480, 0, 640, 360, "b"),
            (500, 420, 500, 280, "d"),
        )
        self.assertTrue(app.refresh(moved))
        self.assertEqual(len(app.panes), 3)
        self.assertIs(app.panes[0].scenery, kept)
        self.assertEqual(swimmer.position.x, 50)
        self.assertFalse(app.refresh(()))
        self.assertEqual(len(app.panes), 3)
        app.stop()

    def test_display_watch_survives_a_failed_poll(self) -> None:
        screen = pygame.Surface((80, 60))
        app = AquariumApp(AquariumSettings(population=0), regions=((0, 0, 80, 60, "only"),))
        calls = {"count": 0}

        def poll():
            calls["count"] += 1
            if calls["count"] == 1:
                raise RuntimeError("display change failed")
            return None

        watch = DisplayWatch(app, poll, interval=1)
        watch.start(screen)
        watch.update(1)
        watch.update(1)
        self.assertEqual(len(app.panes), 1)
        watch.stop()

    def test_alternating_reefs_mirror_the_picture_and_the_bubble_sources(self) -> None:
        plain = Scenery(320, 180, mirrored=False)
        flipped = Scenery(320, 180, mirrored=True)
        original = plain.image()
        mirror = flipped.image()
        self.assertIs(flipped.image(), mirror)
        sample_x, sample_y = 12, 40
        self.assertEqual(original.get_at((sample_x, sample_y)), mirror.get_at((mirror.get_width() - 1 - sample_x, sample_y)))
        self.assertNotEqual(original.get_at((sample_x, sample_y)), mirror.get_at((sample_x, sample_y)))
        across, down = plain.to_screen(0.2, 0.7)
        reflected, down_again = flipped.to_screen(0.2, 0.7)
        self.assertAlmostEqual(across + reflected, 320, delta=0.01)
        self.assertAlmostEqual(down, down_again, delta=0.01)
        left = BubbleSystem(320, 180, scenery=plain)
        right = BubbleSystem(320, 180, scenery=flipped)
        self.assertEqual(left._cap, right._cap)
        left_tubes = sorted(emitter.x for emitter in left._emitters if emitter.kind == "tube")
        right_tubes = sorted(emitter.x for emitter in right._emitters if emitter.kind == "tube")
        self.assertGreater(len(left_tubes), 0)
        self.assertEqual(len(left_tubes), len(right_tubes))
        for mouth, reflected_mouth in zip(left_tubes, reversed(right_tubes)):
            self.assertAlmostEqual(mouth + reflected_mouth, 320, delta=0.05)

    def test_a_fish_keeps_its_course_onto_a_mirrored_monitor(self) -> None:
        rects = ((400, 0, 400, 300, "right"), (0, 0, 400, 300, "left"))
        screen = pygame.Surface((800, 300))
        app = AquariumApp(AquariumSettings(population=0), regions=rects)
        app.start(screen)
        by_name = {pane.region.name: pane for pane in app.panes}
        self.assertFalse(by_name["left"].scenery.mirrored)
        self.assertTrue(by_name["right"].scenery.mirrored)
        fish = Fish(
            YELLOW_TANG,
            pygame.Vector2(360, 120),
            pygame.Vector2(120, 0),
            800,
            300,
            scale=0.6,
            water=app._water,
        )
        fish.offscreen_time = 0
        fish._has_entered = True
        fish.position.update(360, 120)
        fish.heading = 0
        fish.direction = 1
        fish.frames = fish._directed_frames[1]
        fish.velocity.update(fish.cruise_speed, 0)
        fish.target.update(620, 120)
        started = fish.animation_time
        fish.update(0.35, [])
        self.assertGreater(fish.position.x, 400)
        self.assertEqual(fish.offscreen_time, 0)
        self.assertEqual(fish.direction, 1)
        self.assertIs(fish.frames, fish._directed_frames[1])
        self.assertGreater(fish.velocity.x, 0)
        self.assertLess(abs(fish.heading), 0.35)
        self.assertGreater(fish.animation_time, started)
        app.stop()


def _small_six() -> tuple:
    rects = []
    for column in range(3):
        for row in range(2):
            rects.append((column * 36, row * 28, 32, 24, f"{column}-{row}"))
    return tuple(rects)


def _has_open_crossing(water: Water) -> bool:
    for region in water.regions:
        probes = (
            (region.x + region.width + 2, region.y + min(40, region.height / 2), 1, 0),
            (region.x + min(40, region.width / 2), region.y + region.height + 2, 0, 1),
        )
        for x, y, dx, dy in probes:
            if water.outside_edge(x, y, 4, 4, dx, dy) is None:
                return True
    return False


def _bounds(rects) -> tuple[int, int]:
    water = Water.from_rects(rects)
    return int(water.width), int(water.height)


if __name__ == "__main__":
    unittest.main()
