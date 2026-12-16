"""Build the standalone Windows screensaver, dist/Aquarium.scr.

Run from the repository with the project interpreter:

    .venv/Scripts/python.exe windows/build_screensaver.py

The script installs the pinned build tools when they are missing, then packs
one windowed executable. It does not install the screensaver or change the
Windows registry. User settings stay in %LOCALAPPDATA%.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ROOT / "windows"
ENTRY = WINDOWS / "aquarium" / "main.py"
ASSETS = WINDOWS / "aquarium" / "assets"
DIST = ROOT / "dist"
WORK = ROOT / "build" / "pyinstaller"
OUTPUT = DIST / "Aquarium.scr"
REQUIREMENTS = ROOT / "requirements-build.txt"
PYINSTALLER_VERSION = "6.22.3"

HIDDEN_IMPORTS = (
    "engine",
    "fish",
    "bubbles",
    "scenery",
    "layout",
    "species",
    "stage",
    "settings",
    "settings_dialog",
    "resources",
    "host",
    "host.activity",
    "host.arguments",
    "host.display",
    "host.session",
    "host.win32",
)


def main() -> int:
    """Create Aquarium.scr and check that the packaged file can start."""
    if sys.version_info[:2] != (3, 14):
        print(f"Aquarium.scr must be built with Python 3.14, not {sys.version.split()[0]}.", file=sys.stderr)
        return 1
    if not ASSETS.is_dir():
        print(f"Missing artwork folder: {ASSETS}", file=sys.stderr)
        return 1
    _install_build_tools()
    DIST.mkdir(parents=True, exist_ok=True)
    executable = DIST / "Aquarium.exe"
    if executable.exists():
        executable.unlink()
    if OUTPUT.exists():
        OUTPUT.unlink()
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--noconsole",
        "--noupx",
        "--name",
        "Aquarium",
        "--distpath",
        str(DIST),
        "--workpath",
        str(WORK),
        "--specpath",
        str(WORK),
        "--paths",
        str(WINDOWS),
        "--paths",
        str(WINDOWS / "aquarium"),
        "--add-data",
        f"{ASSETS}{os.pathsep}assets",
    ]
    for name in HIDDEN_IMPORTS:
        command.extend(["--hidden-import", name])
    command.append(str(ENTRY))
    completed = subprocess.run(command, cwd=ROOT, check=False)
    if completed.returncode != 0:
        return completed.returncode
    if not executable.is_file():
        print(f"PyInstaller did not write {executable}.", file=sys.stderr)
        return 1
    executable.replace(OUTPUT)
    return _verify(OUTPUT)


def _install_build_tools() -> None:
    """Install the pinned PyInstaller packages when this interpreter lacks them."""
    try:
        from importlib.metadata import version

        if version("pyinstaller") == PYINSTALLER_VERSION:
            return
    except Exception:
        pass
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-r", str(REQUIREMENTS)],
        cwd=ROOT,
        check=True,
    )


def _verify(program: Path) -> int:
    """Confirm the file is a single windowed program with the aquarium inside it."""
    header = program.read_bytes()[:2]
    if header != b"MZ":
        print(f"{program} is not a Windows executable.", file=sys.stderr)
        return 1
    from PyInstaller.archive.readers import CArchiveReader

    archive = CArchiveReader(str(program))
    names = {name.replace("\\", "/") for name in archive.toc}
    required = [
        "assets/reef_background.png",
        "assets/yellow_tang_swim.png",
        "assets/clownfish_swim.png",
        "assets/blue_tang_swim.png",
        "assets/butterflyfish_swim.png",
        "assets/lionfish_swim.png",
        "assets/seahorse_swim.png",
        "assets/stingray_swim.png",
        "assets/reef_shark_swim.png",
        "assets/angelfish_swim.png",
        "assets/royal_gramma_swim.png",
        "SDL2.dll",
        "_tkinter.pyd",
        "tcl90.dll",
        "python314.dll",
    ]
    missing = [name for name in required if name not in names]
    if missing:
        print("Packaged file is missing: " + ", ".join(missing), file=sys.stderr)
        return 1
    if any(name.endswith("settings.json") for name in names):
        print("Packaged file should not contain user settings.", file=sys.stderr)
        return 1
    checks = (
        ([str(program), "/a"], 0),
        ([str(program), "/not-a-mode"], 1),
        ([str(program), "/p"], 1),
        ([str(program), "/s", "extra"], 1),
    )
    for command, expected in checks:
        result = subprocess.run(command, cwd=ROOT.parent, capture_output=True, check=False, timeout=180)
        if result.returncode != expected:
            print(f"{command} exited {result.returncode}, expected {expected}.", file=sys.stderr)
            return 1
    environment = os.environ.copy()
    environment["AQUARIUM_VERIFY_ASSETS"] = "1"
    assets = subprocess.run(
        [str(program)],
        cwd=ROOT.parent,
        env=environment,
        capture_output=True,
        check=False,
        timeout=180,
    )
    if assets.returncode != 0:
        print("Packaged file could not read its artwork.", file=sys.stderr)
        return 1
    if not _settings_window_opens(program):
        return 1
    print(f"Built {program} ({program.stat().st_size} bytes).")
    return 0


def _settings_window_opens(program: Path) -> bool:
    """Start the packaged file with no arguments and close the settings window."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    find_window = user32.FindWindowW
    find_window.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    find_window.restype = wintypes.HWND
    post_message = user32.PostMessageW
    post_message.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    post_message.restype = wintypes.BOOL
    process = subprocess.Popen([str(program)], cwd=ROOT.parent)
    handle = 0
    for _ in range(120):
        handle = find_window(None, "Aquarium Settings")
        if handle:
            break
        if process.poll() is not None:
            print("Settings window exited before it opened.", file=sys.stderr)
            return False
        time.sleep(0.5)
    if not handle:
        process.kill()
        print("Settings window did not open.", file=sys.stderr)
        return False
    post_message(handle, 0x0010, 0, 0)
    try:
        code = process.wait(timeout=20)
    except subprocess.TimeoutExpired:
        process.kill()
        print("Settings window did not close.", file=sys.stderr)
        return False
    if code != 0:
        print(f"Settings window exited {code}.", file=sys.stderr)
        return False
    return True


if __name__ == "__main__":
    raise SystemExit(main())
