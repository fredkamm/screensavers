"""Weather progression stays smooth, capped, and continuous."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from weather import (
    WeatherState,
    distant_fade,
    gust_strength,
    horizon_glow,
    scheduled_depth,
    sky_darkness,
    snowfall_intensity,
    wind_direction,
    wind_strength,
)


class WeatherProgressionTest(unittest.TestCase):
    def test_depth_follows_the_storm_and_then_holds(self) -> None:
        self.assertEqual(scheduled_depth(0), 0.0)
        self.assertLess(scheduled_depth(10), 0.05)
        self.assertGreater(scheduled_depth(30), 0.03)
        self.assertLess(scheduled_depth(30), 0.16)
        self.assertGreater(scheduled_depth(60), 0.18)
        self.assertLess(scheduled_depth(60), 0.40)
        self.assertGreater(scheduled_depth(120), 0.40)
        self.assertLess(scheduled_depth(120), 0.72)
        self.assertAlmostEqual(scheduled_depth(300), 1.0)
        self.assertAlmostEqual(scheduled_depth(480), 1.0)

        previous = -1.0
        for second in range(0, 301):
            depth = scheduled_depth(second)
            self.assertGreaterEqual(depth, previous)
            self.assertLessEqual(depth, 1.0)
            previous = depth

    def test_snowfall_builds_then_keeps_moving(self) -> None:
        samples = [snowfall_intensity(second) for second in (0, 10, 30, 60, 120, 220)]
        self.assertEqual(samples[0], 0.0)
        self.assertLess(samples[1], 0.2)
        self.assertTrue(all(later >= earlier for earlier, later in zip(samples, samples[1:])))
        self.assertGreater(samples[3], 0.3)
        self.assertGreater(samples[4], 0.6)

        previous = snowfall_intensity(0)
        for second in range(1, 301):
            intensity = snowfall_intensity(second)
            self.assertGreaterEqual(intensity + 1e-9, previous)
            self.assertLess(abs(intensity - previous), 0.05)
            previous = intensity

        for second in range(300, 520):
            self.assertLess(abs(snowfall_intensity(second + 1) - snowfall_intensity(second)), 0.05)
        later = [snowfall_intensity(second) for second in range(340, 520, 8)]
        self.assertGreater(min(later), 0.65)
        self.assertGreater(max(later) - min(later), 0.05)
        self.assertLess(max(later), 1.0001)

    def test_wind_and_sky_stay_in_range_and_change_smoothly(self) -> None:
        for second in range(0, 400):
            self.assertGreaterEqual(wind_direction(second), -1.0)
            self.assertLessEqual(wind_direction(second), 1.0)
            self.assertGreaterEqual(wind_strength(second), 0.0)
            self.assertLessEqual(wind_strength(second), 1.0)
            self.assertGreaterEqual(gust_strength(second), 0.0)
            self.assertLessEqual(gust_strength(second), 1.0)
            self.assertGreaterEqual(sky_darkness(second), 0.0)
            self.assertLessEqual(sky_darkness(second), 1.0)
            self.assertGreaterEqual(horizon_glow(second), 0.0)
            self.assertLessEqual(horizon_glow(second), 1.0)
            self.assertGreaterEqual(distant_fade(second), 0.0)
            self.assertLess(abs(wind_direction(second + 1) - wind_direction(second)), 0.08)
            self.assertLess(abs(sky_darkness(second + 1) - sky_darkness(second)), 0.05)

        directions = [wind_direction(second) for second in range(0, 180, 5)]
        self.assertGreater(max(directions) - min(directions), 0.4)
        self.assertGreater(sky_darkness(200), sky_darkness(20))
        self.assertLess(horizon_glow(200), horizon_glow(20))
        gusts = [gust_strength(second + 0.1 * step) for second in range(90, 220) for step in range(10)]
        self.assertGreater(max(gusts), 0.2)

    def test_landed_flakes_add_depth_without_passing_the_cap(self) -> None:
        plain = WeatherState()
        plain.advance(30, landed=0, width=1920)
        self.assertEqual(plain.depth, 0.0)
        boosted = WeatherState()
        boosted.advance(30, landed=20000, width=1920)
        self.assertGreater(boosted.depth, plain.depth)
        self.assertGreater(boosted.depth, 0.02)
        self.assertLessEqual(boosted.depth, 1.0)

        full = WeatherState()
        full.seek(300)
        full.advance(8, landed=100000, width=1920)
        self.assertEqual(full.depth, 1.0)

        state = WeatherState()
        state.advance(2.0, landed=0, width=1920)
        self.assertEqual(state.depth, 0.0)
        previous = 0.0
        for _ in range(40):
            state.advance(0.5, landed=3, width=1920)
            self.assertGreaterEqual(state.depth, previous)
            previous = state.depth
        self.assertGreater(snowfall_intensity(state.elapsed), 0.0)

    def test_the_blizzard_falls_faster_and_hides_the_distance(self) -> None:
        from weather import distant_fade, fall_factor, haze_amount

        self.assertLess(fall_factor(8), fall_factor(70))
        self.assertLess(fall_factor(70), fall_factor(260))
        self.assertLess(fall_factor(260), 1.8)
        self.assertGreater(distant_fade(280), distant_fade(40) + 0.35)
        self.assertGreater(haze_amount(280), haze_amount(40) + 0.35)
        self.assertGreater(wind_strength(280), wind_strength(20) + 0.45)


if __name__ == "__main__":
    unittest.main()
