"""Tests for window-handle checks that do not open the screensaver."""

import sys
import unittest
from pathlib import Path

WINDOWS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WINDOWS))

from host.display import monitor_layout, window_regions
from host.win32 import (
    WS_CAPTION,
    WS_CHILD,
    WS_SYSMENU,
    Monitor,
    client_size,
    embed_window,
    frame_hwnd,
    is_window,
    list_monitors,
    present_owned_dialog,
    release_dialog_owner,
    virtual_screen,
    window_enabled,
    window_owner,
    window_rect,
    window_style,
)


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


class SettingsDialogWindowTest(unittest.TestCase):
    def test_owned_dialog_keeps_its_frame_and_restores_the_parent(self) -> None:
        import tkinter as tk

        parent = tk.Tk()
        parent.title("Screen Saver Settings")
        parent.geometry("480x360+220+160")
        dialog = tk.Toplevel(parent)
        dialog.title("Aquarium Settings")
        dialog.geometry("260x180")
        parent.deiconify()
        dialog.deiconify()
        parent.update()
        dialog.update()
        parent_frame = frame_hwnd(parent.winfo_id())
        try:
            frame = present_owned_dialog(dialog.winfo_id(), parent_frame)
            style = window_style(frame)
            self.assertNotEqual(frame, parent_frame)
            self.assertFalse(style & WS_CHILD)
            self.assertEqual(style & WS_CAPTION, WS_CAPTION)
            self.assertEqual(style & WS_SYSMENU, WS_SYSMENU)
            self.assertEqual(window_owner(frame), parent_frame)
            self.assertFalse(window_enabled(parent_frame))
            self.assertLessEqual(_center_delta(frame, parent_frame), 8)
            release_dialog_owner(parent_frame)
            self.assertTrue(window_enabled(parent_frame))
            self.assertEqual(window_owner(frame), parent_frame)
            dialog.destroy()
        finally:
            parent.destroy()

    def test_preview_embedding_still_removes_the_frame(self) -> None:
        import tkinter as tk

        parent = tk.Tk()
        parent.geometry("200x120+40+40")
        preview = tk.Toplevel(parent)
        preview.geometry("40x30")
        parent.update_idletasks()
        preview.update_idletasks()
        try:
            preview_frame = frame_hwnd(preview.winfo_id())
            embed_window(preview_frame, frame_hwnd(parent.winfo_id()), 80, 60)
            preview_style = window_style(preview_frame)
            self.assertTrue(preview_style & WS_CHILD)
            self.assertFalse(preview_style & WS_CAPTION)
        finally:
            parent.destroy()

    def test_configuration_handle_owns_the_settings_dialog(self) -> None:
        import tkinter as tk

        sys.path.insert(0, str(WINDOWS / "aquarium"))
        from settings_dialog import create_settings_dialog

        parent = tk.Tk()
        parent.geometry("480x360+220+160")
        parent.deiconify()
        parent.update()
        parent_frame = frame_hwnd(parent.winfo_id())
        root = create_settings_dialog(parent_frame)
        root.deiconify()
        root.update()
        try:
            frame = frame_hwnd(root.winfo_id())
            style = window_style(frame)
            self.assertEqual(style & WS_CAPTION, WS_CAPTION)
            self.assertEqual(style & WS_SYSMENU, WS_SYSMENU)
            self.assertFalse(style & WS_CHILD)
            self.assertEqual(window_owner(frame), parent_frame)
            self.assertFalse(window_enabled(parent_frame))
            self.assertLessEqual(_center_delta(frame, parent_frame), 8)
        finally:
            release_dialog_owner(parent_frame)
            root.destroy()
            parent.destroy()

    def test_standalone_settings_keep_a_title_bar_and_its_buttons(self) -> None:
        import tkinter as tk

        sys.path.insert(0, str(WINDOWS / "aquarium"))
        from settings_dialog import create_settings_dialog

        root = create_settings_dialog()
        root.deiconify()
        root.update()
        try:
            frame = frame_hwnd(root.winfo_id())
            style = window_style(frame)
            self.assertEqual(root.title(), "Aquarium Settings")
            self.assertEqual(style & WS_CAPTION, WS_CAPTION)
            self.assertEqual(style & WS_SYSMENU, WS_SYSMENU)
            self.assertFalse(style & WS_CHILD)
            self.assertEqual(window_owner(frame), 0)
            labels = set()

            def collect(widget: tk.Misc) -> None:
                try:
                    labels.add(widget.cget("text"))
                except tk.TclError:
                    pass
                for child in widget.winfo_children():
                    collect(child)

            collect(root)
            self.assertTrue({"OK", "Cancel", "Reset to Defaults", "Frame rate"} <= labels)
            boxes = []

            def find_boxes(widget: tk.Misc) -> None:
                if widget.winfo_class() == "TCombobox":
                    boxes.append(widget)
                for child in widget.winfo_children():
                    find_boxes(child)

            find_boxes(root)
            self.assertEqual([box.get() for box in boxes], ["60"])
            boxes[0].set("30")
            reset = _button_named(root, "Reset to Defaults")
            reset.invoke()
            self.assertEqual(boxes[0].get(), "60")
        finally:
            root.destroy()


def _button_named(widget, label: str):
    import tkinter as tk

    found = []

    def walk(item) -> None:
        try:
            if item.winfo_class() == "TButton" and item.cget("text") == label:
                found.append(item)
        except tk.TclError:
            pass
        for child in item.winfo_children():
            walk(child)

    walk(widget)
    if not found:
        raise AssertionError(f"Missing button {label}")
    return found[0]


def _center_delta(dialog: int, owner: int) -> int:
    dialog_box = window_rect(dialog)
    owner_box = window_rect(owner)
    if dialog_box is None or owner_box is None:
        return 10_000
    dialog_x = (dialog_box[0] + dialog_box[2]) // 2
    dialog_y = (dialog_box[1] + dialog_box[3]) // 2
    owner_x = (owner_box[0] + owner_box[2]) // 2
    owner_y = (owner_box[1] + owner_box[3]) // 2
    return max(abs(dialog_x - owner_x), abs(dialog_y - owner_y))


if __name__ == "__main__":
    unittest.main()
