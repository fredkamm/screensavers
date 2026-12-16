# Developing

Aquarium is the first screensaver in this repository. Windows-specific code lives under `windows/`. A later macOS saver can sit beside that directory without sharing the Win32 host. The aquarium scene itself is the package of modules under `windows/aquarium/`.

## Setup

Use Python 3.14. The Windows executable is built with that version. Create a virtual environment from the repository root and install the runtime library:

```powershell
py -3.14 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` pins `pygame-ce==2.5.8`. Build tools are separate, in `requirements-build.txt`, and are installed by the build script when the pinned PyInstaller is not already present.

## Run from source

From the repository root:

```powershell
.venv\Scripts\python.exe windows\aquarium\main.py
```

With no arguments, that command opens the primary display full screen and closes on Escape or when the window is closed. The cursor is hidden until the process exits. This is the development launch. It is not the packaged no-argument behavior, which opens settings.

## Command-line modes

Windows starts a `.scr` file with one of these switches. A leading `/` or `-` is accepted, and the letter is case-insensitive.

| Arguments | Behavior |
| --- | --- |
| none, from Python | Primary-display development view. Escape closes it. |
| none, from `Aquarium.scr` | Aquarium Settings. |
| `/s` | Full-screen saver over the virtual desktop. Exits on a key, a click, the scroll wheel, or the pointer moving 12 pixels after a one-second grace period. |
| `/c` | Aquarium Settings, with no owner window. |
| `/c:HWND`, `/c HWND` | Aquarium Settings owned by that window. Decimal or `0x` handles. `HWND` `0` means no owner. |
| `/p HWND`, `/p:HWND` | Draw inside the preview window. A missing or zero handle exits with code 1. |
| `/a` | Accepted and ignored, exit code 0. |

`/s` does not take a window handle. Only one of `/s`, `/c`, `/p`, and `/a` may be present. Unknown text exits with code 1. The development process prints the reason. The packaged file has no console, so the same failure is only the exit code.

Preview embedding is unchanged by the settings dialog. `/p` parents the pygame window into the preview area and removes its frame. `/c` keeps Aquarium Settings as a separate owned window with a title bar.

## Settings storage

```text
%LOCALAPPDATA%\Screensavers\Aquarium\settings.json
```

The file is JSON with the keys `population`, `speed`, `bubble_density`, `scenery`, `species`, and `frame_rate`. `frame_rate` may be absent in an older file. It then means 60. Allowed values are 30 and 60. Booleans are `true` or `false`. A file that fails validation is ignored and the built-in defaults are used. Saving replaces the file by writing a temporary file and renaming it. The screensaver does not store settings beside `Aquarium.scr`.

## Tests

From the repository root:

```powershell
.venv\Scripts\python.exe -m unittest windows.tests.test_arguments windows.tests.test_settings windows.tests.test_window windows.tests.test_layout windows.tests.test_displays windows.tests.test_arrangements
```

The tests use the standard library `unittest` module. They open hidden pygame surfaces. They do not launch the full-screen saver.

## Build

```powershell
.venv\Scripts\python.exe windows\build_screensaver.py
```

The script requires Python 3.14. It writes `dist\Aquarium.scr`, a single windowed executable containing the runtime, pygame-ce, the aquarium modules, and `windows/aquarium/assets`. It does not install the screensaver or change the registry.

`build/`, `dist/`, `*.spec`, and `*.scr` are listed in `.gitignore`. The checksum for a published file belongs in `checksums/`, which is the text record, not the binary.

After a rebuild, replace the published digest only when you intend to ship that new file:

```powershell
Get-FileHash -Algorithm SHA256 .\dist\Aquarium.scr
```
