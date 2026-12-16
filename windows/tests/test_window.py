"""Tests for window-handle checks that do not open the screensaver."""

import sys
import unittest
from pathlib import Path

WINDOWS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WINDOWS))

from host.display import monitor_layout, window_regions
from host.win32 import Monitor, client_size, is_window, list_monitors, virtual_screen


class WindowHandleTest(unittest.TestCase):
    def test_invalid_handles_are_rejected(self) -> None:
        self.assertFalse(is_window(None))
        self.assertFalse(is_window(0))
        self.assertFalse(is_window(1))
        self.assertIsNone(client_size(0))

    def test_attached_monitors_have_a_size(self) -> None:
        monitors = list_monitors()
        self.assertGreaterEqual(len(monitors), 1)
        self.assertTrue(any(monitor.primary for monitor in monitors))
        for monitor in monitors:
            self.assertGreater(monitor.width, 0)
            self.assertGreater(monitor.height, 0)
        screen = virtual_screen()
        self.assertGreaterEqual(screen.width, max(monitor.width for monitor in monitors))
        self.assertGreaterEqual(screen.height, max(monitor.height for monitor in monitors))
        for monitor in monitors:
            self.assertGreater(monitor.dpi_x, 0)
            self.assertGreater(monitor.dpi_y, 0)
            self.assertGreaterEqual(monitor.left, screen.left)
            self.assertGreaterEqual(monitor.top, screen.top)
            self.assertLessEqual(monitor.left + monitor.width, screen.left + screen.width)
            self.assertLessEqual(monitor.top + monitor.height, screen.top + screen.height)
        regions, scale_height = monitor_layout()
        self.assertGreaterEqual(len(regions), 1)
        self.assertGreater(scale_height, 0)
        for left, top, width, height, _name in regions:
            self.assertGreaterEqual(left, 0)
            self.assertGreaterEqual(top, 0)
            self.assertGreater(width, 0)
            self.assertGreater(height, 0)

    def test_negative_monitor_positions_become_window_coordinates(self) -> None:
        left = Monitor(-1920, -120, 1920, 1080, primary=False, dpi_x=96, dpi_y=96)
        primary = Monitor(0, 0, 2560, 1440, primary=True, dpi_x=144, dpi_y=144)
        origin = Monitor(-1920, -120, 4480, 1560, primary=True)
        self.assertEqual(
            window_regions([left, primary], origin),
            ((0, 0, 1920, 1080, ""), (1920, 120, 2560, 1440, "")),
        )


if __name__ == "__main__":
    unittest.main()
