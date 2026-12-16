"""Command line understood by a Windows screensaver."""

from dataclasses import dataclass
from typing import Sequence

# Windows passes a parent or preview HWND as a decimal number, sometimes after
# a colon (/p 12345 or /p:12345). A 0x prefix is accepted as well.


class ArgumentError(Exception):
    """The screensaver was started with arguments it cannot use."""


@dataclass(frozen=True)
class LaunchRequest:
    """How this process should run.

    mode is develop, screensaver, configure, preview, or password.
    parent_hwnd is the owner of the settings dialog, when /c included one.
    preview_hwnd is the window that /p asked us to draw inside.
    """

    mode: str
    parent_hwnd: int | None = None
    preview_hwnd: int | None = None


_MODES = {
    "s": "screensaver",
    "c": "configure",
    "p": "preview",
    "a": "password",
}


def select_launch(argv: Sequence[str], *, packaged: bool = False) -> LaunchRequest:
    """Parse switches, then apply the packaged screensaver's no-argument rule.

    A source run with no arguments stays on the development launch. The
    standalone file opens settings instead, which is what happens when that
    file is started by itself. /s, /c, and /p are unchanged either way.
    """
    request = parse_arguments(argv)
    if packaged and request.mode == "develop":
        return LaunchRequest("configure")
    return request


def parse_arguments(argv: Sequence[str]) -> LaunchRequest:
    """Parse screensaver switches.

    No arguments means the development launch. /s runs the saver, /c opens
    settings, and /p draws inside the given preview window. /a is accepted and
    ignored so Windows can keep ownership of the password dialog.
    """
    if not argv:
        return LaunchRequest("develop")

    mode: str | None = None
    hwnd: int | None = None
    index = 0
    while index < len(argv):
        token = argv[index]
        if not token or token[0] not in "/-":
            raise ArgumentError(f"Unrecognized argument: {token}")
        name, separator, inline = token[1:].partition(":")
        key = name.lower()
        if not name or key not in _MODES:
            raise ArgumentError(f"Unrecognized argument: {token}")
        if mode is not None:
            raise ArgumentError("Only one of /s, /c, /p, and /a may be used.")
        mode = _MODES[key]
        if separator:
            if key == "s":
                raise ArgumentError("/s does not take a window handle.")
            hwnd = _parse_hwnd(inline)
        elif key == "p":
            index += 1
            if index >= len(argv):
                raise ArgumentError("Preview mode requires a window handle.")
            hwnd = _parse_hwnd(argv[index])
        elif key in {"c", "a"} and index + 1 < len(argv) and _is_hwnd_token(argv[index + 1]):
            index += 1
            hwnd = _parse_hwnd(argv[index])
        index += 1

    if mode == "preview" and not hwnd:
        raise ArgumentError("Preview mode requires a window handle.")
    if mode == "configure" and hwnd == 0:
        hwnd = None
    return LaunchRequest(
        mode=mode or "develop",
        parent_hwnd=hwnd if mode == "configure" else None,
        preview_hwnd=hwnd if mode == "preview" else None,
    )


def _is_hwnd_token(token: str) -> bool:
    """Return whether this argument is a window handle rather than another switch."""
    if not token or token[0] in "/-":
        return False
    body = token[2:] if token.lower().startswith("0x") else token
    if not body:
        return False
    return all(character in "0123456789abcdefABCDEF" for character in body) and (
        token.lower().startswith("0x") or body.isdigit()
    )


def _parse_hwnd(token: str) -> int:
    """Return a window handle from the decimal or hexadecimal text Windows passes."""
    if not _is_hwnd_token(token):
        raise ArgumentError(f"Invalid window handle: {token}")
    handle = int(token, 16) if token.lower().startswith("0x") else int(token)
    if handle < 0 or handle > 2**64 - 1:
        raise ArgumentError(f"Invalid window handle: {token}")
    return handle
