"""Small Windows window helpers shared by screensaver hosts."""

import sys
import ctypes
from ctypes import wintypes
from dataclasses import dataclass

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79
MONITORINFOF_PRIMARY = 1
GWL_STYLE = -16
WS_CHILD = 0x40000000
WS_VISIBLE = 0x10000000
WS_CLIPSIBLINGS = 0x04000000
WS_POPUP = 0x80000000
WS_CAPTION = 0x00C00000
WS_SYSMENU = 0x00080000
GWLP_HWNDPARENT = -8
GW_OWNER = 4
GA_ROOT = 2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_FRAMECHANGED = 0x0020
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
SWP_SHOWWINDOW = 0x0040
HWND_TOPMOST = ctypes.c_void_p(-1)


@dataclass(frozen=True)
class Monitor:
    """One display, in physical pixels of the virtual desktop.

    left and top may be negative when the display sits above or to the left
    of the primary monitor. dpi_x and dpi_y are that monitor's effective DPI.
    """

    left: int
    top: int
    width: int
    height: int
    primary: bool
    dpi_x: int = 96
    dpi_y: int = 96
    name: str = ""


class WindowError(Exception):
    """A Windows window call failed."""


def _user32():
    """Return user32, or raise when this is not a Windows process."""
    if sys.platform != "win32":
        raise WindowError("Window handles are only available on Windows.")
    user32 = ctypes.windll.user32
    pointer = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.restype = pointer
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.SetWindowLongPtrW.restype = pointer
    user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, pointer]
    user32.SetParent.restype = ctypes.c_void_p
    user32.SetParent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user32.IsWindow.restype = ctypes.c_bool
    user32.IsWindow.argtypes = [ctypes.c_void_p]
    user32.GetClientRect.restype = ctypes.c_bool
    user32.GetClientRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.RECT)]
    user32.SetWindowPos.restype = ctypes.c_bool
    user32.SetWindowPos.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint,
    ]
    user32.MoveWindow.restype = ctypes.c_bool
    user32.MoveWindow.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_bool,
    ]
    user32.GetParent.restype = ctypes.c_void_p
    user32.GetParent.argtypes = [ctypes.c_void_p]
    user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
    user32.SetForegroundWindow.restype = ctypes.c_bool
    user32.GetMonitorInfoW.restype = ctypes.c_bool
    user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    return user32


def enable_dpi_awareness() -> None:
    """Measure every monitor in its own physical pixels before a window is created."""
    if sys.platform != "win32":
        return
    try:
        # -4 is PER_MONITOR_AWARE_V2, so mixed scaling keeps real positions and sizes.
        user32 = ctypes.windll.user32
        user32.SetProcessDpiAwarenessContext.restype = ctypes.c_bool
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            return


def is_window(hwnd: int | None) -> bool:
    """Return whether Windows still recognizes this window handle."""
    if not hwnd or sys.platform != "win32":
        return False
    return bool(_user32().IsWindow(hwnd))


def client_size(hwnd: int) -> tuple[int, int] | None:
    """Return the client width and height, or None when the handle is unusable."""
    if not is_window(hwnd):
        return None
    rect = wintypes.RECT()
    if not _user32().GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    width = rect.right - rect.left
    height = rect.bottom - rect.top
    if width <= 0 or height <= 0:
        return None
    return width, height


def list_monitors() -> list[Monitor]:
    """Return every attached display in physical pixels."""
    enable_dpi_awareness()
    user32 = _user32()
    monitors: list[Monitor] = []

    class _MonitorInfo(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
            ("szDevice", ctypes.c_wchar * 32),
        ]

    callback_type = ctypes.WINFUNCTYPE(
        ctypes.c_bool,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.POINTER(wintypes.RECT),
        ctypes.c_ssize_t,
    )

    def _collect(handle, _device, _rect, _data) -> bool:
        info = _MonitorInfo()
        info.cbSize = ctypes.sizeof(_MonitorInfo)
        if user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            box = info.rcMonitor
            dpi_x, dpi_y = _monitor_dpi(handle)
            monitors.append(
                Monitor(
                    left=int(box.left),
                    top=int(box.top),
                    width=int(box.right - box.left),
                    height=int(box.bottom - box.top),
                    primary=bool(info.dwFlags & MONITORINFOF_PRIMARY),
                    dpi_x=dpi_x,
                    dpi_y=dpi_y,
                    name=str(info.szDevice).rstrip("\x00"),
                )
            )
        return True

    callback = callback_type(_collect)
    user32.EnumDisplayMonitors.restype = ctypes.c_bool
    user32.EnumDisplayMonitors.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        callback_type,
        ctypes.c_ssize_t,
    ]
    if not user32.EnumDisplayMonitors(None, None, callback, 0):
        return []
    return monitors


def _monitor_dpi(handle) -> tuple[int, int]:
    """Return a monitor's effective DPI, or 96 when Windows cannot say."""
    try:
        shcore = ctypes.windll.shcore
        dpi_x = wintypes.UINT()
        dpi_y = wintypes.UINT()
        shcore.GetDpiForMonitor.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.POINTER(wintypes.UINT),
            ctypes.POINTER(wintypes.UINT),
        ]
        shcore.GetDpiForMonitor.restype = ctypes.c_long
        result = shcore.GetDpiForMonitor(handle, 0, ctypes.byref(dpi_x), ctypes.byref(dpi_y))
    except (AttributeError, OSError):
        return 96, 96
    if result != 0 or dpi_x.value <= 0 or dpi_y.value <= 0:
        return 96, 96
    return int(dpi_x.value), int(dpi_y.value)


def virtual_screen() -> Monitor:
    """Return the rectangle that contains every display."""
    enable_dpi_awareness()
    user32 = _user32()
    left = int(user32.GetSystemMetrics(SM_XVIRTUALSCREEN))
    top = int(user32.GetSystemMetrics(SM_YVIRTUALSCREEN))
    width = int(user32.GetSystemMetrics(SM_CXVIRTUALSCREEN))
    height = int(user32.GetSystemMetrics(SM_CYVIRTUALSCREEN))
    if width <= 0 or height <= 0:
        raise WindowError("No active displays were reported.")
    return Monitor(left, top, width, height, primary=True)


def embed_window(child: int, parent: int, width: int, height: int) -> None:
    """Make an existing window a child that fills its parent."""
    user32 = _user32()
    if not user32.IsWindow(child) or not user32.IsWindow(parent):
        raise WindowError("Preview window is not valid.")
    style = int(user32.GetWindowLongPtrW(child, GWL_STYLE)) & 0xFFFFFFFF
    style &= ~WS_POPUP & 0xFFFFFFFF
    style &= ~WS_CAPTION & 0xFFFFFFFF
    style |= WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS
    user32.SetWindowLongPtrW(child, GWL_STYLE, style)
    kernel32 = ctypes.windll.kernel32
    kernel32.SetLastError(0)
    previous = user32.SetParent(child, parent)
    # A window with no previous parent also returns NULL, so the error code decides.
    if not previous and kernel32.GetLastError():
        raise WindowError("Could not place the preview inside the settings window.")
    placed = user32.MoveWindow(child, 0, 0, width, height, True)
    if not placed:
        raise WindowError("Could not size the preview window.")


def cover_screen(hwnd: int, screen: Monitor) -> None:
    """Move a window over the virtual screen and keep it above other windows."""
    user32 = _user32()
    extended = int(user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)) & 0xFFFFFFFF
    extended |= WS_EX_TOPMOST | WS_EX_TOOLWINDOW
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, extended)
    shown = user32.SetWindowPos(
        hwnd,
        HWND_TOPMOST,
        screen.left,
        screen.top,
        screen.width,
        screen.height,
        SWP_SHOWWINDOW,
    )
    if not shown:
        raise WindowError("Could not cover the displays.")
    user32.SetForegroundWindow(hwnd)


# Owners already disabled for a modal settings dialog. Releasing one enables it again.
_modal_owners: set[int] = set()


def frame_hwnd(hwnd: int) -> int:
    """Return the top-level frame that actually owns the title bar.

    Tkinter's winfo_id() is the child window inside that frame. Treating the
    child as the dialog makes Windows reparent it into the Screen Saver
    Settings window and drop the title bar.
    """
    if not is_window(hwnd):
        return int(hwnd or 0)
    user32 = _user32()
    user32.GetAncestor.restype = ctypes.c_void_p
    user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    frame = user32.GetAncestor(hwnd, GA_ROOT)
    return int(frame or hwnd)


def window_style(hwnd: int) -> int:
    """Return the window's style bits."""
    if not is_window(hwnd):
        return 0
    return int(_user32().GetWindowLongPtrW(hwnd, GWL_STYLE)) & 0xFFFFFFFF


def window_owner(hwnd: int) -> int:
    """Return the owner of a top-level window, or 0 when it has none."""
    if not is_window(hwnd):
        return 0
    user32 = _user32()
    user32.GetWindow.restype = ctypes.c_void_p
    user32.GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    owner = user32.GetWindow(hwnd, GW_OWNER)
    return int(owner or 0)


def window_enabled(hwnd: int) -> bool:
    """Return whether the window can accept input."""
    if not is_window(hwnd):
        return False
    user32 = _user32()
    user32.IsWindowEnabled.restype = ctypes.c_bool
    user32.IsWindowEnabled.argtypes = [ctypes.c_void_p]
    return bool(user32.IsWindowEnabled(hwnd))


def window_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    """Return the window's outer rectangle as left, top, right, bottom."""
    if not is_window(hwnd):
        return None
    user32 = _user32()
    user32.GetWindowRect.restype = ctypes.c_bool
    user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.RECT)]
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    return int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)


def own_window(child: int, owner: int) -> int:
    """Own a popup dialog without embedding it in the owner.

    The dialog keeps its title bar, border, and close button. Returns the
    top-level dialog handle. Preview embedding stays in embed_window.
    """
    if not is_window(child) or not is_window(owner):
        return int(child or 0)
    user32 = _user32()
    frame = frame_hwnd(child)
    style = window_style(frame)
    style &= ~WS_CHILD
    style |= WS_CAPTION | WS_SYSMENU
    user32.SetWindowLongPtrW(frame, GWL_STYLE, style)
    user32.SetWindowLongPtrW(frame, GWLP_HWNDPARENT, owner)
    user32.SetWindowPos(
        frame,
        None,
        0,
        0,
        0,
        0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED,
    )
    return frame


def present_owned_dialog(dialog: int, owner: int) -> int:
    """Center a modal settings dialog on its owner and keep the owner disabled."""
    frame = own_window(dialog, owner)
    if not is_window(frame) or not is_window(owner):
        return frame
    user32 = _user32()
    dialog_rect = window_rect(frame)
    owner_rect = window_rect(owner)
    if dialog_rect and owner_rect:
        left, top, right, bottom = dialog_rect
        owner_left, owner_top, owner_right, owner_bottom = owner_rect
        width = right - left
        height = bottom - top
        x = owner_left + ((owner_right - owner_left) - width) // 2
        y = owner_top + ((owner_bottom - owner_top) - height) // 2
        user32.SetWindowPos(frame, None, x, y, width, height, SWP_NOZORDER)
    user32.EnableWindow.restype = ctypes.c_bool
    user32.EnableWindow.argtypes = [ctypes.c_void_p, ctypes.c_bool]
    if owner not in _modal_owners:
        user32.EnableWindow(owner, False)
        _modal_owners.add(int(owner))
    user32.IsWindowVisible.restype = ctypes.c_bool
    user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
    if user32.IsWindowVisible(frame):
        user32.SetForegroundWindow(frame)
    return frame


def release_dialog_owner(owner: int) -> None:
    """Return input to the window that opened the settings dialog."""
    if owner not in _modal_owners:
        return
    _modal_owners.discard(int(owner))
    if not is_window(owner):
        return
    user32 = _user32()
    user32.EnableWindow.restype = ctypes.c_bool
    user32.EnableWindow.argtypes = [ctypes.c_void_p, ctypes.c_bool]
    user32.EnableWindow(owner, True)
    user32.SetForegroundWindow(owner)
