# Screensavers

Original, customizable screensavers for the desktop. Version 1.0.0 ships one saver, Aquarium, for 64-bit Windows. The tree is split so later savers, and a macOS host, can be added beside `windows/` without folding them into the Win32 code.

Aquarium is a retro-inspired reef. Sprite-sheet fish cruise in front of a painted background, bubbles rise from the coral, and the scene fills every connected monitor. It is original artwork and code, in the spirit of the classic desktop aquariums: a quiet tank that appears when the computer is idle.

[Install Aquarium.scr](docs/installing.md) · [Develop and build](docs/developing.md) · [Changelog](CHANGELOG.md)

## Species

Each fish is a horizontal sprite sheet of six frames, facing left. The saver slices the sheet, scales it for the display, and keeps a right-facing copy. Sheets live in `windows/aquarium/assets/`.

| Species | Motion | Notes |
| --- | --- | --- |
| Yellow Tang | Cruise | Mid-speed schooling fish |
| Clownfish | Cruise | Smaller, slightly slower |
| Blue Tang | Cruise | Among the quicker cruisers |
| Copperband Butterflyfish | Cruise | Longer body, moderate pace |
| Lionfish | Cruise | Larger and slower |
| Seahorse | Hover | Stays upright and prefers the lower half of the water |
| Blue-Spotted Stingray | Glide | One at a time, low in the water |
| Blacktip Reef Shark | Patrol | One at a time, wide turns |
| Emperor Angelfish | Curve | Wider, slower arcs |
| Royal Gramma | Cruise | Small reef fish |

You can turn any species off in Aquarium Settings. The shark and the stingray are limited to one each. Every other species is limited to four. The population control asks for a school size from 0 to 40. Species limits can leave the tank with fewer fish than that number.

## Settings

| Setting | Default | Allowed |
| --- | --- | --- |
| Fish population | 26 | 0–40 |
| Swimming speed | 1.0 | 0.5–2.0 |
| Bubble density | 1.0 | 0–2.0 |
| Show reef scenery | On | On or off |
| Species toggles | All on | One switch per species |

When no settings file exists, a multi-monitor desktop scales that default population by the combined area of the displays, using 2560×1440 as the reference, and still clamps the result to 0–40. A saved population is not scaled again. Density `0` disables bubbles. Hiding the reef skips the background picture. Bubbles still rise when density is above zero, and the fish keep swimming.

Saved values go to `%LOCALAPPDATA%\Screensavers\Aquarium\settings.json`, not into the executable.

## Monitors

Windows enumerates active displays, including mixed sizes and positions left of or above the primary monitor. The saver opens one borderless window over the virtual desktop.

Each monitor gets its own reef, scaled to cover that monitor without stretching, and its own bubble field. Monitors are ordered left to right, then top to bottom. The first keeps the original reef. Each following one alternates a horizontal mirror. The mirror is built once when that monitor's scenery is created. Bubble mouths move with the mirrored picture so they still leave the coral and sponge openings. Fish are drawn in the shared window and are not flipped when they cross.

One school simulates the whole desktop. A fish that crosses a shared edge keeps its position, heading, speed, facing, and animation. Gaps between monitors are open water when the fish is heading toward another display. A fish leaves the tank only through an outer edge of the combined area, then can enter again from off screen. The sand line is local to the monitor under the fish.

## How the scene runs

`windows/host` is the Windows host: argument parsing, monitor geometry, the pygame window, and the decision to exit. `windows/aquarium` is the tank. The host calls `start`, then `update(dt)` and `draw` until the session should stop. A future saver can implement that same small surface and reuse the host.

### Sprite animation

A species record stores the sheet path, frame count, and frames per second. On first use the sheet is loaded, checked so its width divides evenly into six frames, and cut into cells. Those cells are scaled to the fish's size and dimmed slightly for depth. The swim clock is `animation_time`, which increases by each frame's `dt`. The visible cell is the clock times the species frame rate, wrapped around the six frames. Facing is chosen from the heading. A right-facing fish uses the pre-flipped frames. Tilt is a rotation of the current frame. The seahorse stays upright.

### Movement

Each fish has a heading, a velocity, and a target. Cruise, hover, glide, curve, and patrol change turn rate, acceleration, and how soon a new target is chosen. Nearby fish add a small push to the desired heading so paths spread out. Speed eases toward the desired speed. The shark patrols with shallow turns. The stingray glides low. The seahorse hovers.

Fish begin off screen and enter over a short random delay, so the tank does not appear full at the first frame. After a pass they sometimes leave through an outer edge and return later. The seabed keeps them above the sand of the monitor they are over. Crossing to another monitor does not reset heading or velocity.

### Delta time

The host loop asks pygame for 60 frames per second. `Clock.tick` returns the milliseconds since the previous tick. That value is divided by 1000 and passed to the scene as seconds. A non-positive step is ignored. The animation clock still receives the whole step. Movement uses at most one second of a single tick, then integrates it in steps of 1/30 second. Heading changes by at most `turn_rate * dt`, and speed changes by at most `acceleration * dt`, so a long hitch does not snap a fish across the desktop in one turn.

Bubbles use the same `dt`. Each bubble's age increases and its height decreases by rise speed times `dt`.

### Work that is not repeated every frame

- The reef source is loaded once. Each monitor caches its cover-scaled image. A mirrored monitor caches the flipped image instead of flipping during draw.
- Each fish caches its scaled frames for both facings.
- Bubble sprites are cached on the bubble system and shared by every monitor. Each monitor still has its own emitters and its own live bubbles.
- There is one fish list for the virtual desktop, not a separate simulation per monitor.
- If a display change keeps a monitor's name and pixel size, that monitor's scenery and bubbles are kept. Fish positions shift with a monitor that is still there.

## Technology

| Piece | Role |
| --- | --- |
| Python 3.14 | Language for the saver and the Windows build |
| pygame-ce 2.5.8 | Window, surfaces, image scaling, and the frame clock. Runtime pin in `requirements.txt` |
| Tkinter | Aquarium Settings dialog, from the Python standard library |
| Win32 via ctypes | Monitors, DPI awareness, preview embedding, and the owned settings window |
| PyInstaller 6.22.3 | Builds the single-file `Aquarium.scr`. Pins are in `requirements-build.txt` |
| unittest | Tests under `windows/tests/` |

## Repository

```text
README.md
CHANGELOG.md
requirements.txt              pygame-ce pin
requirements-build.txt        PyInstaller pins
checksums/Aquarium.scr.sha256 digest of the built screensaver
docs/installing.md            download, install, uninstall
docs/developing.md            environment, modes, tests, build
docs/github-release-v1.0.0.md release-note text for v1.0.0
windows/host/                 reusable Windows screensaver host
windows/aquarium/             Aquarium scene, settings, and assets
windows/aquarium/assets/      reef picture and ten sprite sheets
windows/tests/                automated tests
windows/build_screensaver.py  writes dist/Aquarium.scr
```

`build/`, `dist/`, `*.scr`, and `.venv/` are gitignored. The screensaver binary is a build product. The checksum file is the record that can live in git.

There is no `macos/` tree in 1.0.0. That directory is the intended place for a later Mac host, parallel to `windows/`.

## Screenshots and demonstration

This release does not include screenshots or a video. Nothing in the repository is a stand-in for one.

A demonstration of 1.0.0 is the saver itself: install `Aquarium.scr`, or run `python windows/aquarium/main.py` from a development environment, and let the tank run on the attached monitors. The picture to expect is the reef background, fish from the ten sheets above, and bubbles leaving the reef. On more than one monitor the reefs alternate orientation, and a fish that reaches the shared edge continues onto the next display.

## Release

v1.0.0 notes for GitHub are in [docs/github-release-v1.0.0.md](docs/github-release-v1.0.0.md). Installation, the unsigned executable, and known limitations are in [docs/installing.md](docs/installing.md).
