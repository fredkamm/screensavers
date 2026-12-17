"""Off-axis projection and frustum culling."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from display import Region, layout_viewports
from geometry import extract_planes, look_at, perspective, sphere_in_frustum


def _edges(projection: np.ndarray, near: float = 0.08) -> tuple[float, float, float, float]:
    span_x = 2.0 * near / projection[0, 0]
    sum_x = projection[0, 2] * span_x
    right = (sum_x + span_x) / 2.0
    left = sum_x - right
    span_y = 2.0 * near / projection[1, 1]
    sum_y = projection[1, 2] * span_y
    top = (sum_y + span_y) / 2.0
    bottom = sum_y - top
    return left, right, bottom, top


class ProjectionTests(unittest.TestCase):
    def test_primary_is_centered_and_neighbors_share_an_edge(self) -> None:
        regions = [
            Region(-1920, 0, 1920, 1080, "left", False),
            Region(0, 0, 2560, 1440, "primary", True),
            Region(2560, 200, 1920, 1080, "right", False),
        ]
        viewports = layout_viewports(regions)
        self.assertEqual(len(viewports), 3)
        primary = next(viewport for viewport in viewports if viewport.primary)
        left, right, bottom, top = _edges(primary.projection)
        self.assertAlmostEqual(left, -right, places=4)
        self.assertAlmostEqual(bottom, -top, places=4)
        ordered = sorted(viewports, key=lambda viewport: viewport.x)
        left_edge = _edges(ordered[0].projection)
        primary_edge = _edges(ordered[1].projection)
        right_edge = _edges(ordered[2].projection)
        self.assertAlmostEqual(left_edge[1], primary_edge[0], places=4)
        self.assertAlmostEqual(primary_edge[1], right_edge[0], places=4)
        self.assertGreaterEqual(min(viewport.x for viewport in viewports), 0)
        self.assertGreaterEqual(min(viewport.y for viewport in viewports), 0)

    def test_portrait_and_vertical_stack_share_the_horizontal_edge(self) -> None:
        regions = [
            Region(0, 0, 1080, 1920, "portrait", True),
            Region(0, 1920, 1080, 1920, "below", False),
        ]
        viewports = layout_viewports(regions, fov_y_deg=50.0)
        upper = next(viewport for viewport in viewports if viewport.name == "portrait")
        lower = next(viewport for viewport in viewports if viewport.name == "below")
        upper_edges = _edges(upper.projection)
        lower_edges = _edges(lower.projection)
        self.assertAlmostEqual(upper_edges[2], lower_edges[3], places=4)
        self.assertGreater(upper.height, upper.width)
        self.assertGreater(upper_edges[3] - upper_edges[2], upper_edges[1] - upper_edges[0])
        # The lower monitor is further down the desktop, so its GL origin is lower.
        self.assertLess(lower.y, upper.y)

    def test_many_monitors_are_all_projected(self) -> None:
        regions = [Region(index * 800, (index % 3) * 100, 800, 600, f"m{index}", index == 0) for index in range(12)]
        viewports = layout_viewports(regions)
        self.assertEqual(len(viewports), 12)
        self.assertEqual(sum(1 for viewport in viewports if viewport.primary), 1)

    def test_a_sphere_in_front_is_kept_and_one_behind_is_dropped(self) -> None:
        projection = perspective(np.deg2rad(50.0), 16 / 9, 0.1, 100.0)
        view = look_at(np.array([0.0, 0.0, 5.0]), np.array([0.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))
        planes = extract_planes(projection @ view)
        self.assertTrue(sphere_in_frustum(planes, np.array([0.0, 0.0, 0.0]), 1.0))
        self.assertFalse(sphere_in_frustum(planes, np.array([0.0, 0.0, 30.0]), 1.0))
        self.assertFalse(sphere_in_frustum(planes, np.array([0.0, 40.0, 0.0]), 1.0))
