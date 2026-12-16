"""Tests for multi-monitor water geometry. These do not open a window."""

import sys
import unittest
from pathlib import Path

WINDOWS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WINDOWS / "aquarium"))

from layout import Water, sand_limit

SOURCE = (1672, 941)


class WaterLayoutTest(unittest.TestCase):
    def test_one_monitor_matches_the_original_sand_line(self) -> None:
        water = Water.single(2560, 1440)
        limit = sand_limit(2560, 1440, 48, SOURCE)
        self.assertEqual(water.floor_at(100, 100, 48, SOURCE), limit)
        self.assertEqual(water.left, 0)
        self.assertEqual(water.top, 0)
        self.assertEqual(water.right, 2560)
        self.assertEqual(water.bottom, 1440)
        self.assertIsNone(water.outside_edge(100, 200, 20, 10, 1, 0))
        self.assertEqual(water.outside_edge(-30, 200, 10, 10, -1, 0), "left")
        self.assertIsNone(water.outside_edge(-30, 200, 10, 10, 1, 0))
        self.assertEqual(water.outside_edge(2600, 200, 10, 10, 1, 0), "right")
        self.assertEqual(water.outside_edge(100, -30, 10, 10, 0, -1), "top")

    def test_a_seam_and_a_gap_are_not_exits(self) -> None:
        side_by_side = Water.from_rects(((0, 0, 800, 600), (800, 0, 800, 600)))
        self.assertIsNone(side_by_side.outside_edge(800, 300, 30, 20, 1, 0))
        self.assertEqual(side_by_side.region_at(799, 20).x, 0)
        self.assertEqual(side_by_side.region_at(800, 20).x, 800)

        gap = Water.from_rects(((0, 0, 200, 200), (280, 0, 200, 200)))
        self.assertIsNone(gap.outside_edge(240, 100, 15, 10, 1, 0))
        self.assertEqual(gap.outside_edge(-20, 100, 5, 5, -1, 0), "left")
        self.assertEqual(gap.outside_edge(500, 100, 5, 5, 1, 0), "right")

        notch = Water.from_rects(((0, 0, 2560, 1440), (2560, 0, 1920, 1080)))
        self.assertEqual(notch.outside_edge(3000, 1200, 10, 10, 1, 0), "right")
        self.assertIsNone(notch.outside_edge(3000, 1200, 10, 10, -1, 0))
        self.assertIsNone(notch.outside_edge(2500, 500, 20, 10, 1, 0))

    def test_each_monitor_keeps_its_own_sand_line(self) -> None:
        water = Water.from_rects(((0, 0, 500, 400), (500, 40, 200, 160)))
        tall = water.floor_at(40, 40, 20, SOURCE)
        short = water.floor_at(560, 80, 20, SOURCE)
        self.assertNotEqual(round(tall), round(short))
        self.assertEqual(tall, water.regions[0].y + sand_limit(500, 400, 20, SOURCE))
        self.assertEqual(short, water.regions[1].y + sand_limit(200, 160, 20, SOURCE))

    def test_outer_edges_are_the_monitors_on_the_perimeter(self) -> None:
        water = Water.from_rects(((0, 0, 400, 300), (400, 20, 200, 200)))
        self.assertEqual(tuple(region.x for region in water.regions_on_edge("left")), (0,))
        self.assertEqual(tuple(region.x for region in water.regions_on_edge("right")), (400,))
        self.assertEqual(tuple(region.y for region in water.regions_on_edge("top")), (0,))


if __name__ == "__main__":
    unittest.main()
