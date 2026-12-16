"""Hidden-display checks for per-monitor reefs and a shared school."""

import math
import sys
import unittest
from pathlib import Path

WINDOWS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WINDOWS))
sys.path.insert(0, str(WINDOWS / "aquarium"))

import pygame

from engine import AquariumApp
from fish import Fish
from host.display import monitor_layout
from layout import Water
from scenery import Scenery
from settings import AquariumSettings
from species import YELLOW_TANG


class DisplayRenderingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1, 1), pygame.HIDDEN)

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_one_monitor_matches_a_direct_reef(self) -> None:
        direct = pygame.Surface((320, 180))
        Scenery(320, 180, enabled=True).draw(direct)
        screen = pygame.Surface((320, 180))
        app = AquariumApp(AquariumSettings(population=0), regions=((0, 0, 320, 180),), scale_height=180)
        app.start(screen)
        app.draw(screen)
        self.assertEqual(screen.get_at((12, 20)), direct.get_at((12, 20)))
        self.assertEqual(screen.get_at((160, 90)), direct.get_at((160, 90)))
        self.assertEqual(len(app.panes), 1)

    def test_gaps_stay_black_and_a_hidden_reef_clears_its_monitor(self) -> None:
        screen = pygame.Surface((560, 180))
        screen.fill((255, 0, 255))
        app = AquariumApp(
            AquariumSettings(population=0),
            regions=((0, 0, 320, 180), (360, 36, 192, 108)),
            scale_height=180,
        )
        app.start(screen)
        app.draw(screen)
        self.assertEqual(screen.get_at((340, 90))[:3], (0, 0, 0))
        self.assertNotEqual(screen.get_at((24, 90))[:3], (255, 0, 255))
        covered = pygame.Surface((320, 180))
        covered.fill((255, 0, 255))
        full = AquariumApp(AquariumSettings(population=0), regions=((0, 0, 320, 180),), scale_height=180)
        full.start(covered)
        full.draw(covered)
        direct = pygame.Surface((320, 180))
        Scenery(320, 180).draw(direct)
        self.assertEqual(covered.get_at((0, 0)), direct.get_at((0, 0)))
        self.assertEqual(covered.get_at((319, 179)), direct.get_at((319, 179)))
        hidden = pygame.Surface((200, 120))
        hidden.fill((255, 0, 255))
        off = AquariumApp(
            AquariumSettings(population=0, scenery=False),
            regions=((0, 0, 200, 120),),
            scale_height=120,
        )
        off.start(hidden)
        off.draw(hidden)
        self.assertEqual(hidden.get_at((10, 10))[:3], (0, 0, 0))
        self.assertEqual(hidden.get_at((199, 119))[:3], (0, 0, 0))

    def test_crevice_scan_is_shared_and_mirrors_with_the_reef(self) -> None:
        from bubbles import BubbleSystem, _reef_sources

        plain = Scenery(400, 225, mirrored=False)
        flipped = Scenery(400, 225, mirrored=True)
        self.assertIs(_reef_sources(plain), _reef_sources(flipped))
        left = BubbleSystem(400, 225, scenery=plain)
        right = BubbleSystem(400, 225, scenery=flipped)
        left_reef = sorted(emitter.x for emitter in left._emitters if emitter.kind == "reef")
        right_reef = sorted(emitter.x for emitter in right._emitters if emitter.kind == "reef")
        self.assertGreater(len(left_reef), 0)
        self.assertEqual(len(left_reef), len(right_reef))
        for mouth, reflected in zip(left_reef, reversed(right_reef)):
            self.assertAlmostEqual(mouth + reflected, 400, delta=0.05)

    def test_each_monitor_has_its_own_reef_and_tubes(self) -> None:
        screen = pygame.Surface((560, 180))
        app = AquariumApp(
            AquariumSettings(population=0),
            regions=((0, 0, 320, 180), (360, 36, 192, 108)),
            scale_height=180,
        )
        app.start(screen)
        app.draw(screen)
        self.assertGreater(_brightness(screen.get_at((24, 90))), 8)
        self.assertGreater(_brightness(screen.get_at((400, 120))), 8)
        self.assertEqual(_brightness(screen.get_at((340, 90))), 0)
        self.assertNotEqual(app.panes[0].scenery.image().get_size(), app.panes[1].scenery.image().get_size())
        for pane in app.panes:
            tubes = [emitter for emitter in pane.bubbles._emitters if emitter.kind == "tube"]
            self.assertGreaterEqual(len(tubes), 1)
            self.assertTrue(all(0 <= emitter.x <= pane.region.width for emitter in tubes))
            if pane.scenery.mirrored:
                self.assertGreater(max(emitter.x for emitter in tubes), pane.region.width * 0.65)
            else:
                self.assertLess(min(emitter.x for emitter in tubes), pane.region.width * 0.35)
            self.assertEqual(len(pane.bubbles._bubbles), 0)

    def test_a_fish_crosses_a_seam_without_leaving_or_turning_around(self) -> None:
        water = Water.from_rects(((0, 0, 400, 300), (400, 0, 400, 300)))
        fish = Fish(
            YELLOW_TANG,
            pygame.Vector2(300, 120),
            pygame.Vector2(120, 0),
            800,
            300,
            scale=0.6,
            water=water,
        )
        fish.offscreen_time = 0
        fish._has_entered = True
        fish.position.update(360, 120)
        fish.heading = 0
        fish.direction = 1
        fish.frames = fish._directed_frames[1]
        fish.velocity.update(fish.cruise_speed, 0)
        fish.target.update(760, 120)
        fish.update(0.35, [])
        self.assertGreater(fish.position.x, 400)
        self.assertEqual(fish.offscreen_time, 0)
        self.assertLess(abs(fish.heading), 0.35)
        self.assertGreater(math.cos(fish.heading), 0.9)
        self.assertIsNone(fish._outside_edge())
        fish.position.update(-40, 120)
        fish.heading = math.pi
        self.assertEqual(fish._outside_edge(), "left")
        fish.heading = 0
        self.assertIsNone(fish._outside_edge())

    def test_attached_monitors_keep_separate_floors_and_an_open_seam(self) -> None:
        regions, _scale = monitor_layout()
        water = Water.from_rects(regions)
        self.assertEqual(water.left, 0)
        self.assertEqual(water.top, 0)
        if len(regions) < 2:
            return
        if len({region[3] for region in regions}) > 1:
            floors = {
                round(water.floor_at(region[0] + 40, region[1] + 40, 30, (1672, 941))) for region in regions
            }
            self.assertGreater(len(floors), 1)
        pair = _adjacent_pair(water.regions)
        if pair is None:
            return
        left_region, right_region, seam_y = pair
        fish = Fish(
            YELLOW_TANG,
            pygame.Vector2(40, seam_y),
            pygame.Vector2(140, 0),
            int(water.width),
            int(water.height),
            scale=0.5,
            water=water,
        )
        fish.offscreen_time = 0
        fish._has_entered = True
        fish.position.update(left_region.x + left_region.width - 30, seam_y)
        fish.heading = 0
        fish.direction = 1
        fish.frames = fish._directed_frames[1]
        fish.velocity.update(fish.cruise_speed, 0)
        fish.target.update(right_region.x + right_region.width * 0.5, seam_y)
        before = fish.heading
        fish.update(0.3, [])
        self.assertGreater(fish.position.x, left_region.x + left_region.width)
        self.assertEqual(fish.offscreen_time, 0)
        self.assertLess(abs(fish.heading - before), 0.35)


def _adjacent_pair(regions):
    """Return two monitors that share a vertical side, when the desktop has one."""
    ordered = sorted(regions, key=lambda region: (region.x, region.y))
    for index, left in enumerate(ordered):
        for right in ordered[index + 1 :]:
            overlap_top = max(left.y, right.y)
            overlap_bottom = min(left.y + left.height, right.y + right.height)
            gap = right.x - (left.x + left.width)
            if overlap_bottom - overlap_top > 40 and -2 <= gap <= 80:
                return left, right, (overlap_top + overlap_bottom) / 2
    return None


def _brightness(color: pygame.Color) -> int:
    return int(color.r) + int(color.g) + int(color.b)


if __name__ == "__main__":
    unittest.main()
