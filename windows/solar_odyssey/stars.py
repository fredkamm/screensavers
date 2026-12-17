"""Stars fixed to the celestial sphere, plus a thin shell of nearer dust.

Distant stars are directions. The renderer places them around the camera so
a flight across the system does not swing the constellations. A sparse nearer
shell keeps a little depth without turning the background into streaks.
"""

from __future__ import annotations

import numpy as np


def build_stars(count: int = 11000, seed: int = 11) -> tuple[np.ndarray, np.ndarray]:
    """Distant directions and a small world-space shell. Each row is xyz, rgb, size."""
    rng = np.random.default_rng(seed)
    distant_count = int(count * 0.93)
    near_count = count - distant_count
    distant = _color_stars(rng.normal(0.0, 1.0, size=(distant_count, 3)), rng, locked=True)
    direction = rng.normal(0.0, 1.0, size=(near_count, 3))
    direction /= np.linalg.norm(direction, axis=1, keepdims=True)
    direction[:, 1] = np.sign(direction[:, 1]) * (np.abs(direction[:, 1]) + 0.25)
    direction /= np.linalg.norm(direction, axis=1, keepdims=True)
    radius = rng.uniform(700.0, 1600.0, size=(near_count, 1))
    near = _color_stars(direction * radius, rng, locked=False)
    return distant, near


def _color_stars(positions: np.ndarray, rng: np.random.Generator, locked: bool) -> np.ndarray:
    count = positions.shape[0]
    direction = positions / np.linalg.norm(positions, axis=1, keepdims=True)
    stored = direction if locked else positions
    tint = rng.random((count, 1))
    warm = np.array([1.0, 0.82, 0.62])
    neutral = np.array([0.90, 0.93, 1.0])
    cool = np.array([0.68, 0.78, 1.0])
    color = np.where(tint < 0.16, warm, np.where(tint > 0.84, cool, neutral))
    brightness = rng.power(3.4, size=(count, 1))
    if locked:
        brightness = brightness * 2.4 + 0.08
        size = rng.uniform(1.05, 1.7, size=(count, 1))
        size *= np.where(brightness > 1.4, 1.55, 1.0)
    else:
        brightness = brightness * 0.35 + 0.05
        size = rng.uniform(1.2, 2.2, size=(count, 1))
    data = np.concatenate((stored, color * brightness, size), axis=1)
    return np.ascontiguousarray(data, dtype=np.float32)
