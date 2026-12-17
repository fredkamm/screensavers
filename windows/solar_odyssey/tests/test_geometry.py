"""Mesh generation: seams, normals, rings, and bounded rocks."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from geometry import irregular_mesh, ring_mesh, sphere_mesh


class MeshTests(unittest.TestCase):
    def test_sphere_seam_is_welded_and_uvs_cover_the_texture(self) -> None:
        stacks, slices = 8, 12
        vertices, indices = sphere_mesh(stacks, slices)
        self.assertEqual(vertices.shape[1], 8)
        self.assertLess(int(indices.max()), len(vertices))
        self.assertEqual(len(indices), stacks * slices * 6)
        row = slices + 1
        for y in range(stacks + 1):
            first = vertices[y * row]
            last = vertices[y * row + slices]
            self.assertTrue(np.allclose(first[:3], last[:3], atol=1e-5))
            self.assertAlmostEqual(float(first[6]), 0.0, places=5)
            self.assertAlmostEqual(float(last[6]), 1.0, places=5)
        self.assertGreaterEqual(float(vertices[:, 6].min()), -1e-5)
        self.assertLessEqual(float(vertices[:, 6].max()), 1.0 + 1e-5)
        self.assertGreaterEqual(float(vertices[:, 7].min()), -1e-5)
        self.assertLessEqual(float(vertices[:, 7].max()), 1.0 + 1e-5)
        lengths = np.linalg.norm(vertices[:, 3:6], axis=1)
        self.assertTrue(np.allclose(lengths, 1.0, atol=1e-4))
        self.assertFalse(np.isnan(vertices).any())

    def test_irregular_mesh_stays_near_the_sphere(self) -> None:
        sphere, _indices = sphere_mesh(12, 16)
        rock, indices = irregular_mesh(12, 16, seed=4, amplitude=0.25)
        self.assertLess(int(indices.max()), len(rock))
        base = np.linalg.norm(sphere[:, :3], axis=1)
        displaced = np.linalg.norm(rock[:, :3], axis=1)
        self.assertTrue(np.allclose(base, 1.0, atol=1e-4))
        self.assertGreater(float(np.max(np.abs(displaced - 1.0))), 0.02)
        self.assertLess(float(np.max(displaced)), 1.4)
        self.assertGreater(float(np.min(displaced)), 0.6)
        normals = np.linalg.norm(rock[:, 3:6], axis=1)
        self.assertTrue(np.allclose(normals, 1.0, atol=1e-4))

    def test_ring_radii_and_radial_texture_coordinate(self) -> None:
        vertices, indices = ring_mesh(1.2, 2.4, segments=8)
        radius = np.sqrt(vertices[:, 0] ** 2 + vertices[:, 2] ** 2)
        self.assertAlmostEqual(float(radius.min()), 1.2, places=4)
        self.assertAlmostEqual(float(radius.max()), 2.4, places=4)
        self.assertAlmostEqual(float(vertices[:, 1].max()), 0.0, places=5)
        inner = vertices[:9]
        outer = vertices[9:]
        self.assertTrue(np.allclose(inner[:, 6], 0.0))
        self.assertTrue(np.allclose(outer[:, 6], 1.0))
        self.assertEqual(len(indices), 8 * 6)
