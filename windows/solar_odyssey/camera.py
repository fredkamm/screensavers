"""A continuous flyby from the Sun out to Neptune, then around again.

The path is a chain of approach, flyby, and departure curves. Each curve is
tied to where its target is at that moment, so the planets can keep moving
and the camera never teleports back to a stored opening frame. Orientation
eases on the shortest quaternion arc.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from bodies import SolarSystem
from geometry import normalize, orientation_quat, slerp, view_from_quat
from system import BELT_INNER, BELT_OUTER, BY_NAME

# approach, flyby, depart, in seconds. The sum is the length of one journey.
VISITS: tuple[tuple[str, float, float, float], ...] = (
    ("sun", 48.0, 26.0, 16.0),
    ("mercury", 22.0, 22.0, 14.0),
    ("venus", 24.0, 24.0, 14.0),
    ("earth", 28.0, 36.0, 18.0),
    ("mars", 26.0, 30.0, 16.0),
    ("belt", 20.0, 24.0, 14.0),
    ("jupiter", 30.0, 38.0, 20.0),
    ("saturn", 32.0, 42.0, 21.0),
    ("uranus", 24.0, 26.0, 14.0),
    ("neptune", 28.0, 34.0, 16.0),
)

DESTINATIONS: tuple[str, ...] = tuple(name for name, *_rest in VISITS)

# Arrival pose in body radii: sideways, upward, and distance on the sunlit side.
# The flyby then moves in from this wide view to a closer horizon.
CLOSEST: dict[str, tuple[float, float, float]] = {
    "sun": (0.55, 0.38, 4.4),
    "mercury": (0.8, 0.26, 3.5),
    "venus": (-0.95, 0.42, 3.7),
    "earth": (1.4, 0.3, 8.4),
    "mars": (-1.05, 0.38, 4.3),
    "belt": (0.0, 0.0, 0.0),
    "jupiter": (1.55, -0.35, 7.4),
    "saturn": (0.65, 1.85, 4.8),
    "uranus": (0.4, 1.45, 4.1),
    "neptune": (-1.05, 0.48, 4.1),
}

# Closest distance of the flyby, in body radii. Saturn stays outside the rings.
HORIZON: dict[str, float] = {
    "sun": 2.55,
    "mercury": 1.85,
    "venus": 2.15,
    "earth": 1.62,
    "mars": 1.78,
    "jupiter": 4.9,
    "saturn": 3.2,
    "uranus": 2.35,
    "neptune": 2.2,
}


def journey_duration() -> float:
    """Seconds of one Sun-to-Neptune journey before the next one begins."""
    return float(sum(approach + flyby + depart for _name, approach, flyby, depart in VISITS))


def destination_time(name: str, phase: str = "flyby", fraction: float = 0.5) -> float:
    """Simulated time at which a normal run reaches this part of a visit."""
    elapsed = 0.0
    for visit_name, approach, flyby, depart in VISITS:
        spans = {"approach": approach, "flyby": flyby, "depart": depart}
        if visit_name == name:
            before = 0.0 if phase == "approach" else approach if phase == "flyby" else approach + flyby
            return elapsed + before + spans[phase] * fraction
        elapsed += approach + flyby + depart
    raise KeyError(name)


def ease_out(amount: float) -> float:
    """Starts fast and arrives gently."""
    return 1.0 - (1.0 - amount) ** 3


def ease_in(amount: float) -> float:
    """Leaves gently and finishes fast."""
    return amount ** 3


def smoothstep(amount: float) -> float:
    amount = float(np.clip(amount, 0.0, 1.0))
    return amount * amount * (3.0 - 2.0 * amount)


def _bezier(a: np.ndarray, b: np.ndarray, c: np.ndarray, amount: float) -> np.ndarray:
    remain = 1.0 - amount
    return remain * remain * a + 2.0 * remain * amount * b + amount * amount * c


def _basis(direction: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    incoming = normalize(direction)
    side = np.cross(incoming, np.array([0.0, 1.0, 0.0]))
    if float(np.dot(side, side)) < 1e-8:
        side = np.cross(incoming, np.array([1.0, 0.0, 0.0]))
    side = normalize(side)
    lifted = normalize(np.cross(side, incoming))
    return side, lifted


@dataclass
class Pose:
    position: np.ndarray
    target: np.ndarray
    view: np.ndarray


class Journey:
    """Walks the visit list. ``time`` is the scene clock and is never rewound."""

    def __init__(self, system: SolarSystem, speed: float = 1.0, destination: str | None = None) -> None:
        if speed <= 0.0:
            raise ValueError("Speed must be positive.")
        self.system = system
        self.speed = float(speed)
        self.time = 0.0
        self.index = 0
        self.phase = "approach"
        self.phase_time = 0.0
        self.anchor = np.zeros(3, dtype=np.float64)
        self._quat: np.ndarray | None = None
        self.begin(destination)

    def seek(self, destination: str, phase: str = "flyby", fraction: float = 0.5) -> None:
        """Move the journey clock to a visit. Used by stills and the destination flag."""
        if destination not in DESTINATIONS:
            raise ValueError(f"Unknown destination {destination!r}.")
        if phase not in ("approach", "flyby", "depart"):
            raise ValueError(phase)
        self.index = DESTINATIONS.index(destination)
        self.phase = phase
        self.time = destination_time(destination, phase, fraction)
        self.phase_time = self._phase_length() * float(np.clip(fraction, 0.0, 1.0))
        self.anchor = self._far_point(self.index, self.time)
        self._quat = None

    def begin(self, destination: str | None) -> None:
        """Place the camera at the start of a visit. The scene clock jumps only here, at launch."""
        if destination is None:
            destination = VISITS[0][0]
        if destination not in DESTINATIONS:
            raise ValueError(f"Unknown destination {destination!r}.")
        self.index = DESTINATIONS.index(destination)
        self.phase = "approach"
        self.phase_time = 0.0
        self.time = destination_time(destination, "approach", 0.0)
        self.anchor = self._far_point(self.index, self.time)
        self._quat = None

    def advance(self, dt: float) -> Pose:
        step = max(0.0, dt) * self.speed
        self.time += step
        self.phase_time += step
        guard = 0
        while self.phase_time >= self._phase_length() and guard < 64:
            self.phase_time -= self._phase_length()
            self._advance_phase()
            guard += 1
        return self.pose(dt)

    def pose(self, dt: float = 1.0 / 60.0) -> Pose:
        position = self.path_position()
        target = self.look_target()
        desired = orientation_quat(position, target)
        if self._quat is None:
            self._quat = desired
        else:
            blend = 1.0 - float(np.exp(-3.8 * max(dt, 1.0 / 240.0)))
            self._quat = slerp(self._quat, desired, blend)
        return Pose(position, target, view_from_quat(self._quat, position))

    def path_position(self) -> np.ndarray:
        amount = 0.0 if self._phase_length() <= 0.0 else np.clip(self.phase_time / self._phase_length(), 0.0, 1.0)
        if self.phase == "approach":
            raw = _bezier(self.anchor, self._approach_bend(), self._closest(), ease_out(float(amount)))
        elif self.phase == "flyby":
            raw = self._flyby_position(smoothstep(float(amount)))
        else:
            raw = _bezier(self._depart_join(), self._depart_bend(), self._depart_point(), ease_in(float(amount)))
        return enforce_clearance(raw, self.system, self.time)

    def look_target(self) -> np.ndarray:
        name = DESTINATIONS[self.index]
        focus = self._focus(name, self.time)
        if self.phase != "depart":
            return focus
        amount = 0.0 if self._phase_length() <= 0.0 else np.clip(self.phase_time / self._phase_length(), 0.0, 1.0)
        nxt = self._focus(DESTINATIONS[(self.index + 1) % len(DESTINATIONS)], self.time)
        return (1.0 - ease_in(float(amount))) * focus + ease_in(float(amount)) * nxt

    def _advance_phase(self) -> None:
        if self.phase == "approach":
            self.phase = "flyby"
            return
        if self.phase == "flyby":
            self.phase = "depart"
            return
        # Departure ends where the next approach begins. Capture that point;
        # do not move the planets back to where they were at time zero.
        self.anchor = self._depart_point()
        self.phase = "approach"
        self.index = (self.index + 1) % len(DESTINATIONS)

    def _phase_length(self) -> float:
        _name, approach, flyby, depart = VISITS[self.index]
        return {"approach": approach, "flyby": flyby, "depart": depart}[self.phase]

    def _center_of(self, name: str, time: float) -> np.ndarray:
        if name == "belt":
            return _belt_focus(time)
        return self.system.position(name, time)

    def _focus(self, name: str, time: float) -> np.ndarray:
        """Where to look. The flight path itself stays on ``_center_of``."""
        center = self._center_of(name, time)
        if name == "earth" and self.phase == "flyby":
            amount = 0.0 if self._phase_length() <= 0.0 else self.phase_time / self._phase_length()
            if amount < 0.22:
                return center * 0.74 + self.system.position("moon", time) * 0.26
            return center + self._sunward(center) * BY_NAME["earth"].radius * 0.22
        if name == "jupiter" and self.phase == "flyby" and self.phase_time < self._phase_length() * 0.28:
            return center * 0.82 + self.system.position("ganymede", time) * 0.18
        if name == "saturn":
            return center + self.system.axis("saturn", time) * BY_NAME["saturn"].radius * 0.35
        if name == "mars" and self.phase != "depart":
            return center * 0.82 + self.system.position("phobos", time) * 0.18
        if name == "neptune" and self.phase == "flyby":
            return center * 0.8 + self.system.position("triton", time) * 0.2
        return center

    def _incoming(self) -> np.ndarray:
        previous = DESTINATIONS[(self.index - 1) % len(DESTINATIONS)]
        here = self._center_of(DESTINATIONS[self.index], self.time)
        there = self._center_of(previous, self.time)
        direction = here - there
        if float(np.dot(direction, direction)) < 1e-8:
            direction = np.array([0.0, 0.2, 1.0])
        return normalize(direction)

    def _outgoing(self) -> np.ndarray:
        nxt = DESTINATIONS[(self.index + 1) % len(DESTINATIONS)]
        here = self._center_of(DESTINATIONS[self.index], self.time)
        there = self._center_of(nxt, self.time)
        return normalize(there - here)

    def _radius(self) -> float:
        name = DESTINATIONS[self.index]
        if name == "belt":
            return 2.4
        return BY_NAME[name].radius

    def _sunward(self, center: np.ndarray) -> np.ndarray:
        if float(np.dot(center, center)) < 1.0:
            return normalize(np.array([0.2, 0.28, 1.0]))
        return normalize(-center)

    def _closest(self) -> np.ndarray:
        name = DESTINATIONS[self.index]
        center = self._center_of(name, self.time)
        if name == "belt":
            ahead = center
            angle = 0.35 + self.time * 0.012
            tangent = np.array([-np.sin(angle), 0.0, np.cos(angle)])
            return ahead - tangent * 24.0 + np.array([0.0, 8.0, 0.0])
        radius = self._radius()
        sunward = self._sunward(center)
        side, lifted = _basis(sunward)
        lateral, vertical, distance = CLOSEST[name]
        if name in ("saturn", "uranus"):
            axis = self.system.axis(name, self.time)
            side = normalize(np.cross(axis, sunward))
            if float(np.dot(side, side)) < 1e-8:
                side = np.array([1.0, 0.0, 0.0])
            return center + sunward * distance * radius + axis * vertical * radius + side * lateral * radius
        return center + sunward * distance * radius + side * lateral * radius + lifted * vertical * radius

    def _horizon(self) -> np.ndarray:
        name = DESTINATIONS[self.index]
        center = self._center_of(name, self.time)
        if name == "belt":
            return self._closest()
        wide = self._closest()
        offset = wide - center
        distance = float(np.linalg.norm(offset))
        near = HORIZON[name] * self._radius()
        if distance < 1e-6:
            return wide
        return center + offset * (near / distance)

    def _flyby_position(self, amount: float) -> np.ndarray:
        if amount < 0.5:
            blend = ease_out(amount / 0.5)
            return (1.0 - blend) * self._closest() + blend * self._horizon()
        blend = ease_in((amount - 0.5) / 0.5)
        return _bezier(self._horizon(), self._exit_bend(), self._depart_join(), blend)

    def _far_point(self, index: int, time: float) -> np.ndarray:
        saved = (self.index, self.time)
        self.index = index
        self.time = time
        closest = self._closest()
        direction = self._incoming()
        radius = self._radius()
        self.index, self.time = saved
        return closest - direction * max(radius * 26.0, 36.0)

    def _approach_bend(self) -> np.ndarray:
        side, lifted = _basis(self._incoming())
        return self.anchor * 0.42 + self._closest() * 0.58 + side * self._radius() * 1.6 + lifted * self._radius() * 0.45

    def _exit_bend(self) -> np.ndarray:
        center = self._center_of(DESTINATIONS[self.index], self.time)
        horizon = self._horizon()
        offset = horizon - center
        side, lifted = _basis(normalize(offset) if float(np.dot(offset, offset)) > 1e-8 else self._outgoing())
        swung = offset + side * self._radius() * 2.4 + self._outgoing() * self._radius() * 2.2 + lifted * self._radius() * 0.4
        length = float(np.linalg.norm(swung))
        if length < 1e-6:
            return horizon
        return center + swung * (max(self._radius() * 3.4, 6.0) / length)

    def _depart_join(self) -> np.ndarray:
        center = self._center_of(DESTINATIONS[self.index], self.time)
        if DESTINATIONS[self.index] == "belt":
            return self._closest()
        return center + self._outgoing() * max(self._radius() * 6.5, 12.0)

    def _depart_bend(self) -> np.ndarray:
        return self._depart_join() * 0.45 + self._depart_point() * 0.55

    def _depart_point(self) -> np.ndarray:
        center = self._center_of(DESTINATIONS[self.index], self.time)
        return center + self._outgoing() * max(self._radius() * 9.0, 8.0)


def _belt_focus(time: float) -> np.ndarray:
    """A point above the dense part of the belt, moving with the field."""
    angle = 0.35 + time * 0.012
    radius = (BELT_INNER + BELT_OUTER) * 0.5
    return np.array([np.cos(angle) * radius, 6.0, np.sin(angle) * radius], dtype=np.float64)


def enforce_clearance(position: np.ndarray, system: SolarSystem, time: float) -> np.ndarray:
    """Push the camera back outside every solid body and Saturn's ring disc."""
    point = np.array(position, dtype=np.float64, copy=True)
    for spec in system.bodies:
        center = system.position(spec.name, time)
        offset = point - center
        distance = float(np.linalg.norm(offset))
        limit = spec.radius * (2.15 if spec.name == "sun" else 1.22)
        if spec.rings is not None:
            axis = system.axis(spec.name, time)
            height = float(np.dot(offset, axis))
            radial = float(np.linalg.norm(offset - axis * height))
            inner = spec.radius * spec.rings[0]
            outer = spec.radius * spec.rings[1]
            if inner * 0.92 < radial < outer * 1.08 and abs(height) < spec.radius * 0.18:
                direction = 1.0 if height >= 0.0 else -1.0
                point = point + axis * (direction * spec.radius * 0.18 - height)
                offset = point - center
                distance = float(np.linalg.norm(offset))
        if distance < limit:
            if distance < 1e-6:
                offset = np.array([0.0, limit, 0.0])
                distance = limit
            point = center + offset * (limit / distance)
    return point
