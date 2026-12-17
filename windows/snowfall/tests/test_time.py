"""The same elapsed time lands on the same state at 30 and 60 frames per second."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from scene import SnowfallApp, simulation_steps
from snow import SnowField
from weather import WeatherState


def _mean_drop(flakes, field) -> float:
    before = {id(flake): flake.y for flake in flakes}
    drops = [flake.y - before[id(flake)] for flake in field.flakes() if id(flake) in before]
    if not drops:
        return 0.0
    return sum(drops) / len(drops)


def _snow_pose(dt: float, steps: int) -> list[tuple]:
    field = SnowField(480, 270, seed=6, scale=1.0)
    field.fill(0.55, wind_x=-0.25)
    for _ in range(steps):
        field.update(dt, intensity=0.55, wind_x=-0.25, wind_strength=0.4, gust=0.0)
    return [
        (flake.layer, round(flake.x, 3), round(flake.y, 3), flake.sprite)
        for flake in field.flakes()
    ]


class FrameRateTest(unittest.TestCase):
    def test_weather_depth_matches_across_step_sizes(self) -> None:
        fine = WeatherState()
        coarse = WeatherState()
        for _ in range(60):
            fine.advance(1 / 60)
        for _ in range(30):
            coarse.advance(1 / 30)
        self.assertAlmostEqual(fine.elapsed, coarse.elapsed, places=9)
        self.assertAlmostEqual(fine.depth, coarse.depth, places=6)

        whole = WeatherState()
        whole.advance(1.0)
        self.assertAlmostEqual(whole.elapsed, fine.elapsed, places=9)
        self.assertAlmostEqual(whole.depth, fine.depth, places=6)

    def test_flakes_match_at_30_and_60(self) -> None:
        self.assertEqual(_snow_pose(1 / 60, 60), _snow_pose(1 / 30, 30))

    def test_frame_rate_is_only_30_or_60(self) -> None:
        self.assertEqual(SnowfallApp(frame_rate=30).frame_rate, 30)
        self.assertEqual(SnowfallApp(frame_rate=60).frame_rate, 60)
        with self.assertRaises(ValueError):
            SnowfallApp(frame_rate=45)
        with self.assertRaises(ValueError):
            SnowfallApp(time_scale=0)

    def test_rate_speeds_the_clock_not_the_step(self) -> None:
        real, weather = simulation_steps(1 / 60, 1)
        self.assertAlmostEqual(real, 1 / 60)
        self.assertAlmostEqual(weather, 1 / 60)
        real, weather = simulation_steps(1 / 60, 12)
        self.assertAlmostEqual(real, 1 / 60)
        self.assertAlmostEqual(weather, 0.2)
        self.assertLess(real, weather)
        real, weather = simulation_steps(1.0, 10)
        self.assertAlmostEqual(real, 0.25)
        self.assertAlmostEqual(weather, 2.0)

    def test_accelerated_weather_does_not_speed_flakes(self) -> None:
        import pygame

        pygame.init()
        screen = pygame.display.set_mode((960, 540))
        slow = SnowfallApp(seed=4, start_time=40.0, time_scale=1.0)
        fast = SnowfallApp(seed=4, start_time=40.0, time_scale=12.0)
        slow.start(screen)
        fast.start(screen)
        slow.update(1 / 30)
        fast.update(1 / 30)
        slow_pose = [(round(flake.x, 3), round(flake.y, 3)) for flake in slow.snow.flakes()]
        fast_pose = [(round(flake.x, 3), round(flake.y, 3)) for flake in fast.snow.flakes()]
        self.assertEqual(slow_pose, fast_pose)
        self.assertGreater(fast.weather.elapsed, slow.weather.elapsed + 0.2)
        slow.stop()
        fast.stop()

    def test_five_times_moves_the_storm_and_not_the_flakes(self) -> None:
        import pygame

        pygame.init()
        screen = pygame.display.set_mode((960, 540))
        calm = SnowfallApp(seed=5, start_time=50.0, time_scale=1.0)
        rushed = SnowfallApp(seed=5, start_time=50.0, time_scale=5.0)
        calm.start(screen)
        rushed.start(screen)
        for _ in range(30):
            calm.update(1 / 60)
            rushed.update(1 / 60)
        self.assertGreater(rushed.weather.elapsed, calm.weather.elapsed + 1.5)
        self.assertGreater(rushed.weather.depth, calm.weather.depth)
        self.assertLess(rushed.snow.count(), rushed.snow.max_count + 1)
        from weather import fall_factor

        self.assertGreater(fall_factor(240), fall_factor(15) * 1.5)
        calm.stop()
        rushed.stop()


if __name__ == "__main__":
    unittest.main()
