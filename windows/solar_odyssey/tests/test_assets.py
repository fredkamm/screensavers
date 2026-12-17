"""The downloaded textures still match the manifest."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from system import BODIES, verify_assets


class AssetTests(unittest.TestCase):
    def test_manifest_matches_the_files_the_scene_uses(self) -> None:
        verify_assets()
        used = []
        for body in BODIES:
            used.extend(path for path in (body.texture, body.night, body.clouds, body.ring_texture) if path)
        self.assertIn("assets/planets/2k_earth_daymap.jpg", used)
        self.assertIn("assets/planets/2k_earth_nightmap.jpg", used)
        self.assertIn("assets/planets/2k_earth_clouds.jpg", used)
        self.assertIn("assets/rings/2k_saturn_ring_alpha.png", used)
        self.assertIn("assets/moons/triton.jpg", used)
        self.assertTrue(all(not path.startswith("http") for path in used))
        titan = next(body for body in BODIES if body.name == "titan")
        self.assertIsNone(titan.texture)
        self.assertEqual(titan.shader, "titan")
