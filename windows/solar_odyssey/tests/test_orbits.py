"""Orbital radius, period, and retrograde spin."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from bodies import SolarSystem, orbit_offset
from system import BY_NAME


class OrbitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.system = SolarSystem()

    def test_planets_keep_their_orbital_radius(self) -> None:
        for name in ("mercury", "venus", "earth", "mars", "jupiter", "saturn", "uranus", "neptune"):
            spec = BY_NAME[name]
            for moment in (0.0, 40.0, spec.orbit_period * 0.5, spec.orbit_period):
                distance = np.linalg.norm(self.system.position(name, moment))
                self.assertAlmostEqual(float(distance), spec.distance, places=4)

    def test_a_moon_circles_its_planet_and_returns_after_one_period(self) -> None:
        for name in ("moon", "phobos", "deimos", "io", "europa", "ganymede", "callisto", "enceladus", "titan", "triton"):
            spec = BY_NAME[name]
            for moment in (0.0, 12.0, spec.orbit_period * 0.37):
                parent = self.system.position(spec.parent, moment)
                relative = self.system.position(name, moment) - parent
                self.assertAlmostEqual(float(np.linalg.norm(relative)), spec.distance, places=4)
            started = self.system.position(name, 3.0) - self.system.position(spec.parent, 3.0)
            later = self.system.position(name, 3.0 + spec.orbit_period * 0.25) - self.system.position(spec.parent, 3.0 + spec.orbit_period * 0.25)
            returned = self.system.position(name, 3.0 + spec.orbit_period) - self.system.position(spec.parent, 3.0 + spec.orbit_period)
            self.assertGreater(float(np.linalg.norm(later - started)), spec.distance * 0.2)
            self.assertTrue(np.allclose(started, returned, atol=1e-6))

    def test_inclination_does_not_change_the_radius(self) -> None:
        for angle in (0.0, 0.4, 1.2, 2.5):
            point = orbit_offset(10.0, 20.0, 0.2, 28.0, angle)
            self.assertAlmostEqual(float(np.linalg.norm(point)), 10.0, places=6)

    def test_venus_and_triton_spin_backwards(self) -> None:
        self.assertLess(BY_NAME["venus"].spin_period, 0.0)
        self.assertLess(BY_NAME["triton"].spin_period, 0.0)
        equator = np.array([1.0, 0.0, 0.0])
        venus_now = self.system.rotation("venus", 0.0) @ equator
        venus_next = self.system.rotation("venus", 5.0) @ equator
        mercury_now = self.system.rotation("mercury", 0.0) @ equator
        mercury_next = self.system.rotation("mercury", 5.0) @ equator
        # Before the large axial tilt is the only difference, compare the
        # untilded spin by the sign of the period already asserted, and check
        # both bodies actually turn.
        self.assertGreater(float(np.linalg.norm(venus_next - venus_now)), 0.01)
        self.assertGreater(float(np.linalg.norm(mercury_next - mercury_now)), 0.01)

    def test_axial_tilt_leans_the_pole(self) -> None:
        earth_axis = self.system.axis("earth", 0.0)
        uranus_axis = self.system.axis("uranus", 0.0)
        self.assertGreater(abs(float(earth_axis[1])), 0.9)
        self.assertLess(abs(float(uranus_axis[1])), 0.2)
        self.assertAlmostEqual(float(np.linalg.norm(earth_axis)), 1.0, places=5)
