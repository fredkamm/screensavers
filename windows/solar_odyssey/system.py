"""Cinematic layout of the solar system.

Sizes, distances, and speeds are compressed so a journey can move from the
Sun to Neptune in one sitting and still read as our solar system. Nothing
here is a scientific scale model: the real Sun is about a hundred Earths
across, and Neptune is thirty astronomical units out. Those ratios would
leave the camera either inside a star or staring at a dot.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class BodySpec:
    """One textured body. Orbital numbers are cinematic, not ephemerides."""

    name: str
    kind: str
    radius: float
    distance: float = 0.0
    parent: str | None = None
    texture: str | None = None
    night: str | None = None
    clouds: str | None = None
    ring_texture: str | None = None
    orbit_period: float = 1.0
    orbit_phase: float = 0.0
    inclination_deg: float = 0.0
    tilt_deg: float = 0.0
    spin_period: float = 120.0
    cloud_period: float | None = None
    atmosphere: tuple[float, float, float] | None = None
    atmosphere_height: float = 1.025
    atmosphere_strength: float = 0.55
    atmosphere_power: float = 2.4
    atmosphere_mie: float = 0.22
    irregular: float = 0.0
    rings: tuple[float, float] | None = None
    shader: str = "planet"
    specular: float = 0.0


def _bodies() -> tuple[BodySpec, ...]:
    return (
        BodySpec("sun", "star", 6.2, texture="assets/planets/2k_sun.jpg", spin_period=90.0, shader="sun"),
        BodySpec(
            "mercury",
            "planet",
            0.45,
            distance=95.0,
            texture="assets/planets/2k_mercury.jpg",
            orbit_period=90.0,
            orbit_phase=0.4,
            inclination_deg=3.0,
            tilt_deg=0.03,
            spin_period=220.0,
        ),
        BodySpec(
            "venus",
            "planet",
            0.95,
            distance=160.0,
            texture="assets/planets/2k_venus_surface.jpg",
            clouds="assets/planets/2k_venus_atmosphere.jpg",
            orbit_period=140.0,
            orbit_phase=1.1,
            inclination_deg=1.5,
            tilt_deg=177.4,
            spin_period=-260.0,
            cloud_period=-180.0,
            atmosphere=(0.95, 0.62, 0.32),
            atmosphere_height=1.07,
            atmosphere_strength=0.85,
            atmosphere_power=1.7,
            atmosphere_mie=0.55,
            shader="venus",
        ),
        BodySpec(
            "earth",
            "planet",
            1.0,
            distance=230.0,
            texture="assets/planets/2k_earth_daymap.jpg",
            night="assets/planets/2k_earth_nightmap.jpg",
            clouds="assets/planets/2k_earth_clouds.jpg",
            orbit_period=180.0,
            orbit_phase=2.2,
            inclination_deg=0.0,
            tilt_deg=23.44,
            spin_period=170.0,
            cloud_period=130.0,
            atmosphere=(0.25, 0.48, 0.95),
            atmosphere_height=1.04,
            atmosphere_strength=0.22,
            atmosphere_power=3.2,
            atmosphere_mie=0.12,
            shader="earth",
        ),
        BodySpec(
            "moon",
            "moon",
            0.27,
            distance=4.4,
            parent="earth",
            texture="assets/moons/2k_moon.jpg",
            orbit_period=75.0,
            orbit_phase=0.9,
            inclination_deg=5.1,
            tilt_deg=6.7,
            spin_period=75.0,
        ),
        BodySpec(
            "mars",
            "planet",
            0.53,
            distance=360.0,
            texture="assets/planets/2k_mars.jpg",
            orbit_period=240.0,
            orbit_phase=0.6,
            inclination_deg=1.8,
            tilt_deg=25.2,
            spin_period=175.0,
            atmosphere=(0.78, 0.34, 0.18),
            atmosphere_height=1.022,
            atmosphere_strength=0.16,
            atmosphere_power=3.0,
            atmosphere_mie=0.45,
        ),
        BodySpec(
            "phobos",
            "moon",
            0.09,
            distance=1.15,
            parent="mars",
            texture="assets/moons/phobos.jpg",
            orbit_period=26.0,
            orbit_phase=0.3,
            inclination_deg=2.0,
            spin_period=26.0,
            irregular=0.22,
            shader="planet",
        ),
        BodySpec(
            "deimos",
            "moon",
            0.055,
            distance=1.85,
            parent="mars",
            texture="assets/moons/deimos.jpg",
            orbit_period=48.0,
            orbit_phase=2.4,
            inclination_deg=4.0,
            spin_period=48.0,
            irregular=0.30,
        ),
        BodySpec(
            "jupiter",
            "planet",
            3.6,
            distance=780.0,
            texture="assets/planets/2k_jupiter.jpg",
            orbit_period=420.0,
            orbit_phase=2.6,
            inclination_deg=0.8,
            tilt_deg=3.13,
            spin_period=52.0,
            atmosphere=(0.72, 0.58, 0.42),
            atmosphere_height=1.035,
            atmosphere_strength=0.10,
            atmosphere_power=3.2,
            atmosphere_mie=0.12,
        ),
        BodySpec("io", "moon", 0.29, 6.4, "jupiter", "assets/moons/io.jpg", orbit_period=34.0, orbit_phase=0.2, inclination_deg=0.5, spin_period=34.0, atmosphere=(0.95, 0.75, 0.35), atmosphere_height=1.04, atmosphere_strength=0.18, atmosphere_power=3.2),
        BodySpec("europa", "moon", 0.25, 8.2, "jupiter", "assets/moons/europa.jpg", orbit_period=46.0, orbit_phase=1.4, inclination_deg=0.8, spin_period=46.0, specular=0.72),
        BodySpec("ganymede", "moon", 0.41, 10.6, "jupiter", "assets/moons/ganymede.jpg", orbit_period=64.0, orbit_phase=2.7, inclination_deg=0.6, spin_period=64.0),
        BodySpec("callisto", "moon", 0.38, 14.2, "jupiter", "assets/moons/callisto.jpg", orbit_period=96.0, orbit_phase=4.2, inclination_deg=1.1, spin_period=96.0),
        BodySpec(
            "saturn",
            "planet",
            3.05,
            distance=1180.0,
            texture="assets/planets/2k_saturn.jpg",
            ring_texture="assets/rings/2k_saturn_ring_alpha.png",
            orbit_period=560.0,
            orbit_phase=1.3,
            inclination_deg=1.2,
            tilt_deg=26.73,
            spin_period=68.0,
            atmosphere=(0.78, 0.64, 0.42),
            atmosphere_height=1.035,
            atmosphere_strength=0.09,
            atmosphere_power=3.2,
            atmosphere_mie=0.10,
            rings=(1.18, 2.32),
        ),
        BodySpec("enceladus", "moon", 0.13, 5.5, "saturn", "assets/moons/enceladus.jpg", orbit_period=38.0, orbit_phase=0.5, inclination_deg=0.4, spin_period=38.0, specular=0.8),
        BodySpec(
            "titan",
            "moon",
            0.42,
            distance=11.8,
            parent="saturn",
            orbit_period=86.0,
            orbit_phase=2.1,
            inclination_deg=0.6,
            spin_period=86.0,
            atmosphere=(0.90, 0.48, 0.16),
            atmosphere_height=1.14,
            atmosphere_strength=0.9,
            atmosphere_power=1.55,
            atmosphere_mie=0.6,
            shader="titan",
        ),
        BodySpec(
            "uranus",
            "planet",
            1.7,
            distance=1720.0,
            texture="assets/planets/2k_uranus.jpg",
            orbit_period=700.0,
            orbit_phase=3.4,
            inclination_deg=0.6,
            tilt_deg=97.77,
            spin_period=95.0,
            atmosphere=(0.42, 0.78, 0.86),
            atmosphere_height=1.04,
            atmosphere_strength=0.28,
            atmosphere_power=2.4,
            atmosphere_mie=0.15,
        ),
        BodySpec(
            "neptune",
            "planet",
            1.65,
            distance=2280.0,
            texture="assets/planets/2k_neptune.jpg",
            orbit_period=820.0,
            orbit_phase=5.1,
            inclination_deg=0.9,
            tilt_deg=28.32,
            spin_period=88.0,
            atmosphere=(0.18, 0.35, 0.92),
            atmosphere_height=1.04,
            atmosphere_strength=0.32,
            atmosphere_power=2.4,
            atmosphere_mie=0.12,
        ),
        BodySpec(
            "triton",
            "moon",
            0.22,
            distance=5.6,
            parent="neptune",
            texture="assets/moons/triton.jpg",
            orbit_period=58.0,
            orbit_phase=1.7,
            inclination_deg=12.0,
            tilt_deg=0.0,
            spin_period=-58.0,
            specular=0.38,
        ),
    )


BODIES: tuple[BodySpec, ...] = _bodies()
BY_NAME: dict[str, BodySpec] = {body.name: body for body in BODIES}

# Radial band used by the asteroid field. The camera skims above this band.
BELT_INNER = 460.0
BELT_OUTER = 620.0


def verify_assets(root: Path | None = None) -> None:
    """Raise if a manifest entry is missing, resized, or checksum-mismatched."""
    base = ROOT if root is None else Path(root)
    manifest_path = base / "assets" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    problems: list[str] = []
    for asset in manifest["assets"]:
        path = base / asset["path"]
        if not path.is_file():
            problems.append(f"missing {asset['path']}")
            continue
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != asset["sha256"] or len(data) != asset["bytes"]:
            problems.append(f"checksum {asset['path']}")
    required = [body.texture for body in BODIES if body.texture]
    required += [body.night for body in BODIES if body.night]
    required += [body.clouds for body in BODIES if body.clouds]
    required += [body.ring_texture for body in BODIES if body.ring_texture]
    listed = {asset["path"] for asset in manifest["assets"]}
    for relative in required:
        if relative not in listed:
            problems.append(f"unlisted {relative}")
    if problems:
        raise RuntimeError("Asset check failed: " + "; ".join(problems))
