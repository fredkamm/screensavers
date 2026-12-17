"""Snowflake motion is seeded, bounded, and not a single shared velocity."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from constants import LAYERS
from snow import SnowField


def _pose(field: SnowField) -> list[tuple]:
    return [
        (flake.layer, round(flake.x, 4), round(flake.y, 4), flake.sprite)
        for flake in field.flakes()
    ]


def _run(seed: int, dt: float, steps: int) -> list[tuple]:
    field = SnowField(480, 270, seed=seed, scale=1.0)
    field.fill(0.65, wind_x=0.35)
    for _ in range(steps):
        field.update(dt, intensity=0.65, wind_x=0.35, wind_strength=0.55, gust=0.1)
    return _pose(field)


class SnowMotionTest(unittest.TestCase):
    def test_the_same_seed_repeats_and_another_seed_does_not(self) -> None:
        self.assertEqual(_run(4, 1 / 60, 20), _run(4, 1 / 60, 20))
        self.assertNotEqual(_run(4, 1 / 60, 20), _run(9, 1 / 60, 20))

    def test_flakes_fall_at_different_speeds_and_drift_with_the_wind(self) -> None:
        field = SnowField(640, 360, seed=3, scale=1.0)
        field.fill(1.0, wind_x=0.0)
        speeds = [flake.speed for flake in field.flakes()]
        self.assertGreater(len(speeds), 20)
        self.assertGreater(max(speeds) - min(speeds), 20.0)
        before = {id(flake): (flake.x, flake.y) for flake in field.flakes()}
        field.update(0.35, intensity=1.0, wind_x=0.85, wind_strength=1.0, gust=0.0)
        drops = []
        drifts = []
        for flake in field.flakes():
            if id(flake) not in before:
                continue
            x0, y0 = before[id(flake)]
            drops.append(flake.y - y0)
            drifts.append(flake.x - x0)
        self.assertGreater(len(drops), 10)
        self.assertTrue(all(drop > 0.0 for drop in drops))
        self.assertGreater(max(drops) - min(drops), 2.0)
        self.assertGreater(sum(drifts) / len(drifts), 1.0)

    def test_new_flakes_enter_from_outside_the_view(self) -> None:
        field = SnowField(400, 240, seed=5, scale=1.0)
        field.update(1 / 60, intensity=0.25, wind_x=-0.6, wind_strength=0.4, gust=0.0)
        outside = [
            flake
            for flake in field.flakes()
            if flake.y < 0.0 or flake.x < 0.0 or flake.x > field.width
        ]
        self.assertGreater(len(outside), 0)

    def test_the_field_stays_inside_its_cap(self) -> None:
        field = SnowField(1920, 1080, seed=2, scale=1.0)
        field.fill(1.0, wind_x=0.2)
        self.assertGreater(field.count(), 200)
        self.assertLessEqual(field.count(), field.max_count)
        for _ in range(20):
            field.update(1 / 30, intensity=1.0, wind_x=0.4, wind_strength=0.8, gust=0.3)
        self.assertGreater(field.count(), 200)
        self.assertLessEqual(field.count(), field.max_count)
        self.assertEqual(field.target_count(0, 0.0), 0)

    def test_a_flake_leaves_when_it_crosses_the_snow_surface(self) -> None:
        field = SnowField(400, 300, seed=8, scale=1.0)
        flake = field._make(2, LAYERS[2], in_view=True, wind_x=0.0)
        field.layers[2].append(flake)
        flake.x = 200.0
        flake.y = 40.0
        flake.speed = 100.0

        def ground_at(x: float) -> float:
            return 120.0

        field.update(1.0, intensity=0.2, wind_x=0.0, wind_strength=0.0, gust=0.0, ground_at=ground_at, fall=1.0)
        self.assertNotIn(flake, field.flakes())
        self.assertGreater(len(field.landings), 0)

    def test_no_snow_means_no_flakes(self) -> None:
        field = SnowField(800, 450, seed=1, scale=1.0)
        field.update(1.0, intensity=0.0, wind_x=0.0, wind_strength=0.0, gust=0.0)
        self.assertEqual(field.count(), 0)


if __name__ == "__main__":
    unittest.main()
