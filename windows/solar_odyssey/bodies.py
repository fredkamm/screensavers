"""Where each body is, and how it is turned, at a given time.

Positions are pure functions of time. The scene does not store a trail, and
a later journey continues from the same clock instead of snapping back to
the opening arrangement.
"""

from __future__ import annotations

import numpy as np

from geometry import model_matrix, rotation_x, rotation_y
from system import BODIES, BY_NAME, BodySpec


def orbit_offset(distance: float, period: float, phase: float, inclination_deg: float, time: float) -> np.ndarray:
    """Circular orbit of fixed radius, tilted by an inclination around X."""
    if distance == 0.0:
        return np.zeros(3, dtype=np.float64)
    angle = phase + (2.0 * np.pi * time / period)
    inclination = np.deg2rad(inclination_deg)
    cos_i = np.cos(inclination)
    sin_i = np.sin(inclination)
    cos_a = np.cos(angle)
    sin_a = np.sin(angle)
    return np.array(
        [cos_a * distance, sin_a * distance * sin_i, sin_a * distance * cos_i],
        dtype=np.float64,
    )


def body_rotation(spec: BodySpec, time: float, period: float | None = None) -> np.ndarray:
    """Spin about Y, then lean the axis by the body's obliquity."""
    spin_period = spec.spin_period if period is None else period
    spin = 2.0 * np.pi * time / spin_period
    tilt = np.deg2rad(spec.tilt_deg)
    return rotation_x(tilt) @ rotation_y(spin)


class SolarSystem:
    """The Sun, the planets, and the moons that travel with them."""

    def __init__(self, bodies: tuple[BodySpec, ...] = BODIES) -> None:
        self.bodies = bodies
        self.by_name = {body.name: body for body in bodies}

    def position(self, name: str, time: float) -> np.ndarray:
        spec = self.by_name[name]
        local = orbit_offset(spec.distance, spec.orbit_period, spec.orbit_phase, spec.inclination_deg, time)
        if spec.parent is None:
            return local
        return self.position(spec.parent, time) + local

    def rotation(self, name: str, time: float, *, clouds: bool = False) -> np.ndarray:
        spec = self.by_name[name]
        period = spec.cloud_period if clouds and spec.cloud_period is not None else None
        return body_rotation(spec, time, period)

    def axis(self, name: str, time: float) -> np.ndarray:
        """Unit spin axis in world space, after the axial tilt."""
        return self.rotation(name, time) @ np.array([0.0, 1.0, 0.0])

    def model(self, name: str, time: float, *, radius_scale: float = 1.0, clouds: bool = False) -> np.ndarray:
        spec = self.by_name[name]
        return model_matrix(self.position(name, time), self.rotation(name, time, clouds=clouds), spec.radius * radius_scale)


def sun_position() -> np.ndarray:
    """The Sun stays at the origin. It is the light."""
    return np.zeros(3, dtype=np.float64)


# Imported by tests that want the catalog without constructing a system.
CATALOG = BY_NAME
