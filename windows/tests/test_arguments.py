"""Tests for screensaver command-line parsing."""

import subprocess
import sys
import unittest
from pathlib import Path

WINDOWS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WINDOWS))

from host.arguments import ArgumentError, parse_arguments, select_launch

MAIN = WINDOWS / "aquarium" / "main.py"
PYTHON = Path(sys.executable)


class ParseArgumentsTest(unittest.TestCase):
    def test_no_arguments_keeps_the_development_launch(self) -> None:
        request = parse_arguments([])
        self.assertEqual(request.mode, "develop")
        self.assertIsNone(request.parent_hwnd)
        self.assertIsNone(request.preview_hwnd)
        self.assertEqual(select_launch([]).mode, "develop")

    def test_packaged_file_without_arguments_opens_settings(self) -> None:
        self.assertEqual(select_launch([], packaged=True).mode, "configure")
        self.assertEqual(select_launch(["/s"], packaged=True).mode, "screensaver")
        self.assertEqual(select_launch(["/c"], packaged=True).mode, "configure")
        self.assertEqual(select_launch(["/p", "99"], packaged=True).preview_hwnd, 99)
        self.assertEqual(select_launch(["/a"], packaged=True).mode, "password")

    def test_screensaver_switch_is_case_insensitive(self) -> None:
        self.assertEqual(parse_arguments(["/s"]).mode, "screensaver")
        self.assertEqual(parse_arguments(["/S"]).mode, "screensaver")
        self.assertEqual(parse_arguments(["-s"]).mode, "screensaver")

    def test_configure_accepts_hwnd_formats(self) -> None:
        self.assertIsNone(parse_arguments(["/c"]).parent_hwnd)
        self.assertEqual(parse_arguments(["/c:12345"]).parent_hwnd, 12345)
        self.assertEqual(parse_arguments(["/c", "12345"]).parent_hwnd, 12345)
        self.assertEqual(parse_arguments(["/C", "00042"]).parent_hwnd, 42)
        self.assertEqual(parse_arguments(["/c:0x10"]).parent_hwnd, 16)
        self.assertIsNone(parse_arguments(["/c:0"]).parent_hwnd)

    def test_preview_requires_a_window(self) -> None:
        self.assertEqual(parse_arguments(["/p", "99"]).preview_hwnd, 99)
        self.assertEqual(parse_arguments(["/p:99"]).preview_hwnd, 99)
        self.assertEqual(parse_arguments(["-p", "99"]).preview_hwnd, 99)
        with self.assertRaises(ArgumentError):
            parse_arguments(["/p"])
        with self.assertRaises(ArgumentError):
            parse_arguments(["/p:"])
        with self.assertRaises(ArgumentError):
            parse_arguments(["/p", "0"])
        with self.assertRaises(ArgumentError):
            parse_arguments(["/p:0"])
        with self.assertRaises(ArgumentError):
            parse_arguments(["/p", "abc"])
        with self.assertRaises(ArgumentError):
            parse_arguments(["/p", "/s"])

    def test_password_switch_is_accepted(self) -> None:
        self.assertEqual(parse_arguments(["/a"]).mode, "password")
        self.assertEqual(parse_arguments(["/a:15"]).mode, "password")
        self.assertEqual(parse_arguments(["/a", "15"]).mode, "password")

    def test_invalid_arguments_are_rejected(self) -> None:
        for argv in (["/q"], ["screensaver"], ["/s", "extra"], ["/s:"], ["/s", "/c"], ["/c:"], ["/p:-4"]):
            with self.assertRaises(ArgumentError):
                parse_arguments(argv)

    def test_program_rejects_unknown_arguments_without_opening_a_window(self) -> None:
        result = subprocess.run(
            [str(PYTHON), str(MAIN), "/not-a-mode"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Unrecognized argument", result.stderr)

    def test_program_ignores_the_password_switch(self) -> None:
        result = subprocess.run(
            [str(PYTHON), str(MAIN), "/a"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")

    def test_program_rejects_a_missing_preview_window(self) -> None:
        result = subprocess.run(
            [str(PYTHON), str(MAIN), "/p", "0"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("window handle", result.stderr.lower())


if __name__ == "__main__":
    unittest.main()
