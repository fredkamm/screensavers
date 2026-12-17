"""Ground cover grows in place, respects the mask, and stops at full depth."""

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

SNOW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SNOW))

import pygame

from accumulation import Composer
from atmosphere import Atmosphere
from weather import WeatherState


def _luma(color: tuple[int, int, int, int]) -> float:
    return 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]


def _masked(image: pygame.Surface, mask: pygame.Surface) -> float:
    work = image.copy()
    work.blit(mask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return _luma(pygame.transform.average_color(work))


class AccumulationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((32, 32))
        cls.composer = Composer()
        cls.atmosphere = Atmosphere(cls.composer.sky, cls.composer.ground)

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_geometry_matches_the_plates(self) -> None:
        self.assertEqual(self.composer.size, (1672, 941))
        self.assertEqual(self.composer.initial.get_size(), self.composer.moderate.get_size())
        self.assertEqual(self.composer.initial.get_size(), self.composer.heavy.get_size())

    def test_coverage_grows_then_stops_at_the_ground(self) -> None:
        bare = pygame.transform.average_color(self.composer.ground_coverage(0.0, 0.0, 0.0))
        self.assertLess(_luma(bare), 2.0)

        previous = 0.0
        for depth in (0.12, 0.28, 0.5, 0.75, 1.0):
            coverage = self.composer.ground_coverage(depth, 0.0, 0.0)
            reading = _luma(pygame.transform.average_color(coverage))
            self.assertGreaterEqual(reading, previous)
            previous = reading

        full = self.composer.ground_coverage(1.0, 0.0, 0.0)
        meadow = pygame.Rect(360, 800, 900, 120)
        self.assertGreater(_luma(pygame.transform.average_color(full, meadow)), 180.0)
        sky = pygame.Rect(700, 40, 280, 180)
        self.assertLess(_luma(pygame.transform.average_color(full, sky)), 8.0)

        light = _luma(pygame.transform.average_color(self.composer.ground_coverage(0.45, 0.0, 0.0)))
        heavy = _luma(pygame.transform.average_color(self.composer.ground_coverage(0.45, 0.0, 0.0, heavy=True)))
        self.assertGreater(light, heavy + 4.0)

    def test_wind_shifts_cover_across_the_meadow(self) -> None:
        toward_right = self.composer.ground_coverage(0.16, 1.0, 1.0)
        toward_left = self.composer.ground_coverage(0.16, -1.0, 1.0)
        width, height = self.composer.size
        meadow_top = 760
        left = pygame.Rect(0, meadow_top, width // 2, height - meadow_top)
        right = pygame.Rect(width // 2, meadow_top, width - width // 2, height - meadow_top)
        right_wind = _luma(pygame.transform.average_color(toward_right, right))
        left_wind = _luma(pygame.transform.average_color(toward_right, left))
        self.assertGreater(right_wind, left_wind + 2.0)
        self.assertGreater(
            _luma(pygame.transform.average_color(toward_left, left)),
            _luma(pygame.transform.average_color(toward_left, right)) + 2.0,
        )

    def test_full_cover_brightens_the_ground_and_the_sky_goes_darker(self) -> None:
        opening = WeatherState()
        opening.seek(0)
        buried = WeatherState()
        buried.seek(300)
        bare = self.composer.compose(opening.snapshot(), None)
        deep = self.composer.compose(buried.snapshot(), None)
        deep = self.atmosphere.grade_haze(self.atmosphere.grade_sky(deep, buried.snapshot()), buried.snapshot())
        self.assertGreater(_masked(deep, self.composer.ground), _masked(bare, self.composer.ground) + 5.0)
        self.assertLess(_masked(deep, self.composer.sky), _masked(bare, self.composer.sky) - 1.0)

    def test_full_depth_covers_every_ground_pixel(self) -> None:
        coverage = self.composer.ground_coverage(1.0, 0.0, 0.0)
        width, height = self.composer.size
        ground = self.composer._ground_hard
        missed = 0
        seen = 0
        for x in range(20, width - 20, 11):
            for y in range(0, height, 7):
                if ground.get_at((x, y))[0] < 250:
                    continue
                seen += 1
                if coverage.get_at((x, y))[0] < 200:
                    missed += 1
        self.assertGreater(seen, 80)
        self.assertLessEqual(missed, 6)

    def test_the_bank_is_solid_and_its_edge_is_uneven(self) -> None:
        coverage = self.composer.ground_coverage(0.45, 0.0, 0.0)
        width, height = self.composer.size
        ground = self.composer._ground_hard
        edges: list[int] = []
        holes = 0
        for x in range(24, width - 24, 14):
            edge = None
            for y in range(height):
                if ground.get_at((x, y))[0] < 250 or coverage.get_at((x, y))[0] < 200:
                    continue
                edge = y
                break
            if edge is None:
                continue
            edges.append(edge)
            for y in range(edge + 1, height):
                if ground.get_at((x, y))[0] < 250:
                    continue
                if coverage.get_at((x, y))[0] < 200:
                    holes += 1
                    break
        self.assertGreater(len(edges), 20)
        self.assertEqual(holes, 0)
        self.assertGreater(max(edges) - min(edges), 24)

    def test_a_landing_deepens_the_neighboring_ground(self) -> None:
        from accumulation import DepositGrid

        even = self.composer.ground_coverage(0.35, 0.0, 0.0)
        cols = 96
        values = [0.0] * cols
        values[70] = 1.0
        values[71] = 0.6
        values[69] = 0.6
        piled = self.composer.ground_coverage(0.35, 0.0, 0.0, deposit=DepositGrid(cols, 1, values))
        width, height = self.composer.size
        focus = int(70 / cols * width)
        buried = 0
        for x in range(focus - 40, focus + 40):
            for y in range(700, height):
                if piled.get_at((x, y))[0] > even.get_at((x, y))[0] + 40:
                    buried += 1
        self.assertGreater(buried, 30)

    def test_the_crest_above_the_surface_stays_uncovered(self) -> None:
        state = WeatherState()
        state.seek(90)
        snap = state.snapshot()
        plate = self.composer.compose(snap, None)
        coverage = self.composer.ground_coverage(snap.depth, 0.0, 0.0)
        width, height = self.composer.size
        opening = self.composer.initial
        ground = self.composer._ground_hard
        leaked = 0
        seen = 0
        for x in range(0, width, 8):
            for y in range(560, height, 6):
                if ground.get_at((x, y))[0] < 250 or coverage.get_at((x, y))[0] > 12:
                    continue
                seen += 1
                now = plate.get_at((x, y))
                then = opening.get_at((x, y))
                if (now[0] + now[1] + now[2]) - (then[0] + then[1] + then[2]) > 18:
                    leaked += 1
        self.assertGreater(seen, 40)
        self.assertLessEqual(leaked, 4)

    def test_the_snowline_rises_with_depth(self) -> None:
        early = self.composer.ground_y(0.05, 0.0)
        late = self.composer.ground_y(0.05, 1.0)
        self.assertLess(late, early)


if __name__ == "__main__":
    unittest.main()
