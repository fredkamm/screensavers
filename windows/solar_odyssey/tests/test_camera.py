"""Camera path, timing, and orientation."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from bodies import SolarSystem
from camera import DESTINATIONS, Journey, destination_time, ease_in, ease_out, journey_duration, smoothstep
from geometry import look_at, slerp
from system import BY_NAME


class CameraTests(unittest.TestCase):
    def test_one_journey_lasts_about_twelve_minutes(self) -> None:
        self.assertGreaterEqual(journey_duration(), 600.0)
        self.assertLessEqual(journey_duration(), 900.0)
        self.assertEqual(DESTINATIONS[0], "sun")
        self.assertEqual(DESTINATIONS[-1], "neptune")

    def test_easing_holds_the_ends(self) -> None:
        self.assertAlmostEqual(ease_out(0.0), 0.0)
        self.assertAlmostEqual(ease_out(1.0), 1.0)
        self.assertAlmostEqual(ease_in(0.0), 0.0)
        self.assertAlmostEqual(ease_in(1.0), 1.0)
        self.assertLess(ease_out(0.01), 0.05)
        self.assertGreater(ease_in(0.99), 0.9)
        self.assertAlmostEqual(smoothstep(0.0), 0.0)
        self.assertAlmostEqual(smoothstep(1.0), 1.0)
        self.assertAlmostEqual(smoothstep(0.5), 0.5)

    def test_slerp_takes_the_short_arc(self) -> None:
        start = np.array([0.0, 0.0, 0.0, 1.0])
        middle = slerp(start, -start, 0.5)
        self.assertGreater(float(np.dot(middle, start)), 0.99)

    def test_look_at_puts_the_target_in_front(self) -> None:
        view = look_at(np.array([0.0, 0.0, 5.0]), np.array([0.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))
        target = view @ np.array([0.0, 0.0, 0.0, 1.0])
        self.assertLess(float(target[2]), 0.0)
        behind = view @ np.array([0.0, 0.0, 20.0, 1.0])
        self.assertGreater(float(behind[2]), 0.0)

    def test_speed_scales_the_clock_and_a_jump_starts_at_that_body(self) -> None:
        system = SolarSystem()
        normal = Journey(system, speed=1.0)
        fast = Journey(system, speed=8.0)
        normal.advance(1.0)
        fast.advance(1.0)
        self.assertAlmostEqual(normal.time, 1.0, places=5)
        self.assertAlmostEqual(fast.time, 8.0, places=5)
        saturn = Journey(system, destination="saturn")
        self.assertEqual(DESTINATIONS[saturn.index], "saturn")
        self.assertAlmostEqual(saturn.time, destination_time("saturn", "approach", 0.0), places=5)
        distance = np.linalg.norm(saturn.path_position() - system.position("saturn", saturn.time))
        self.assertGreater(distance, BY_NAME["saturn"].radius * 8.0)

    def test_path_does_not_teleport_or_enter_a_body(self) -> None:
        system = SolarSystem()
        journey = Journey(system)
        previous = journey.path_position().copy()
        largest = 0.0
        samples = int(journey_duration() / 0.25)
        for _ in range(samples):
            journey.advance(0.25)
            position = journey.path_position()
            largest = max(largest, float(np.linalg.norm(position - previous)))
            previous = position
            self.assertTrue(np.isfinite(position).all())
            for spec in system.bodies:
                gap = np.linalg.norm(position - system.position(spec.name, journey.time))
                self.assertGreater(gap, spec.radius * 1.05)
        # The Neptune-to-Sun return is a long continuous cruise. A real jump is hundreds of units.
        self.assertLess(largest, 70.0)
        self.assertGreater(journey.time, journey_duration() * 0.9)

    def test_orientation_changes_gradually(self) -> None:
        journey = Journey(SolarSystem())
        previous = None
        worst = 1.0
        for _ in range(2400):
            journey.advance(1.0 / 60.0)
            current = journey._quat
            if previous is not None:
                worst = min(worst, abs(float(np.dot(previous, current))))
            previous = current.copy()
        self.assertGreater(worst, 0.98)

    def test_the_next_journey_continues_the_clock(self) -> None:
        system = SolarSystem()
        journey = Journey(system)
        sun_at_start = system.position("neptune", 0.0).copy()
        journey.time = journey_duration() - 0.05
        journey.index = len(DESTINATIONS) - 1
        journey.phase = "depart"
        journey.phase_time = journey._phase_length() - 0.05
        journey.anchor = journey.path_position()
        journey.advance(0.2)
        self.assertEqual(DESTINATIONS[journey.index], "sun")
        self.assertGreater(journey.time, journey_duration())
        self.assertFalse(np.allclose(system.position("neptune", journey.time), sun_at_start))
        self.assertTrue(np.isfinite(journey.path_position()).all())
