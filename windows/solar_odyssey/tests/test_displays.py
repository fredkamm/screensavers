"""Display layouts, including the monitors Windows reports right now."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from display import Region, layout_viewports, regions_from_host, window_size


class DisplayLayoutTests(unittest.TestCase):
    def test_windows_monitors_become_one_shared_layout(self) -> None:
        regions = regions_from_host()
        self.assertGreaterEqual(len(regions), 1)
        self.assertTrue(any(region.primary for region in regions))
        for region in regions:
            self.assertGreater(region.width, 0)
            self.assertGreater(region.height, 0)
            self.assertGreaterEqual(region.x, 0)
            self.assertGreaterEqual(region.y, 0)
        viewports = layout_viewports(regions)
        self.assertEqual(len(viewports), len(regions))
        width, height = window_size(regions)
        for viewport in viewports:
            self.assertGreaterEqual(viewport.x, 0)
            self.assertGreaterEqual(viewport.y, 0)
            self.assertLessEqual(viewport.x + viewport.width, width)
            self.assertLessEqual(viewport.y + viewport.height, height)
        self.assertEqual(sum(1 for viewport in viewports if viewport.primary), 1)

    def test_a_gap_between_monitors_is_not_a_second_scene(self) -> None:
        regions = [
            Region(0, 0, 800, 600, "a", True),
            Region(1000, 40, 640, 480, "b", False),
        ]
        viewports = layout_viewports(regions)
        self.assertEqual(len(viewports), 2)
        covered = sum(viewport.width * viewport.height for viewport in viewports)
        width, height = window_size(regions)
        self.assertLess(covered, width * height)
        self.assertEqual(viewports[0].projection.shape, (4, 4))
        self.assertEqual(viewports[1].projection.shape, (4, 4))
