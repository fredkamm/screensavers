# Aquarium

Original, retro-inspired reef screensaver for 64-bit Windows. Sprite-sheet fish cruise in front of a painted background, bubbles rise from the coral, and the scene fills every connected monitor.

Install and uninstall steps are in [docs/installing.md](../../docs/installing.md). Building from source is in [docs/developing.md](../../docs/developing.md). The collection catalog is the [repository README](../../README.md).

## Species

Each fish is a horizontal sprite sheet of six frames, facing left. The saver slices the sheet, scales it for the display, and keeps a right-facing copy. Sheets live in `assets/`.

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

Any species can be turned off in Aquarium Settings. The shark and the stingray are limited to one each. Every other species is limited to four. Population asks for a school size from 0 to 40. Species limits can leave the tank with fewer fish than that number.

## Settings

| Setting | Default | Allowed |
| --- | --- | --- |
| Fish population | 26 | 0–40 |
| Swimming speed | 1.0 | 0.5–2.0 |
| Bubble density | 1.0 | 0–2.0 |
| Frame rate | 60 | 30 or 60 |
| Show reef scenery | On | On or off |
| Species toggles | All on | One switch per species |

When no settings file exists, a multi-monitor desktop scales that default population by the combined area of the displays, using 2560×1440 as the reference, and still clamps the result to 0–40. A saved population is not scaled again. Density `0` disables bubbles. Hiding the reef skips the background picture. Bubbles still rise when density is above zero, and the fish keep swimming.

Saved values go to `%LOCALAPPDATA%\Screensavers\Aquarium\settings.json`, not into the executable. A file saved before frame rate existed still loads. The missing value is 60. Reset to Defaults puts 60 back in the form and does not write the file until OK.

## Monitors

Windows enumerates active displays, including mixed sizes and positions left of or above the primary monitor. The saver opens one borderless window over the virtual desktop.

Each monitor gets its own reef, scaled to cover that monitor without stretching, and its own bubble field. Monitors are ordered left to right, then top to bottom. The first keeps the original reef. Each following one alternates a horizontal mirror. The mirror is built once when that monitor's scenery is created. Bubble mouths move with the mirrored picture so they still leave the coral and sponge openings. Fish are drawn in the shared window and are not flipped when they cross.

One school simulates the whole desktop. A fish that crosses a shared edge keeps its position, heading, speed, facing, and animation. Gaps between monitors are open water when the fish is heading toward another display. A fish leaves the tank only through an outer edge of the combined area, then can enter again from off screen. The sand line is local to the monitor under the fish.

## How the scene runs

`windows/host` is the Windows host: argument parsing, monitor geometry, the pygame window, and the decision to exit. This directory is the tank. The host calls `start`, then `update(dt)` and `draw` until the session should stop. Another Windows saver can implement that same surface and reuse the host.

### Sprite animation

A species record stores the sheet path, frame count, and frames per second. On first use the sheet is loaded, checked so its width divides evenly into six frames, and cut into cells. Those cells are scaled to the fish's size and dimmed slightly for depth. The swim clock is `animation_time`, which increases by each frame's `dt`. The visible cell is the clock times the species frame rate, wrapped around the six frames. Facing is chosen from the heading. A right-facing fish uses the pre-flipped frames. Tilt is a rotation of the current frame. The seahorse stays upright.

### Movement

Each fish has a heading, a velocity, and a target. Cruise, hover, glide, curve, and patrol change turn rate, acceleration, and how soon a new target is chosen. Nearby fish add a small push to the desired heading so paths spread out. Speed eases toward the desired speed. The shark patrols with shallow turns. The stingray glides low. The seahorse hovers.

Fish begin off screen and enter over a short random delay, so the tank does not appear full at the first frame. After a pass they sometimes leave through an outer edge and return later. The seabed keeps them above the sand of the monitor they are over. Crossing to another monitor does not reset heading or velocity.

### Delta time

The host loop asks pygame for 60 frames per second. `Clock.tick` returns the milliseconds since the previous tick. That value is divided by 1000 and passed to the scene as seconds. A non-positive step is ignored. The animation clock still receives the whole step. Movement uses at most one second of a single tick, then integrates it in steps of 1/30 second. Heading changes by at most `turn_rate * dt`, and speed changes by at most `acceleration * dt`, so a long hitch does not snap a fish across the desktop in one turn.

Bubbles use the same `dt`. Each bubble's age increases and its height decreases by rise speed times `dt`.

### Work that is not repeated every frame

- The reef source is loaded once. Each monitor caches its cover-scaled image, composited onto black so a later blit replaces every pixel it covers. A mirrored monitor caches the flipped image instead of flipping during draw.
- Crevice points are scanned once on that source image. Each monitor maps the same fractions through its own picture, including a mirrored one.
- The window is cleared only where a reef will not paint: gaps between monitors, and any monitor with scenery turned off.
- Each fish caches its scaled frames for both facings.
- Bubble sprites are cached on the bubble system and shared by every monitor. Each monitor still has its own emitters and its own live bubbles.
- There is one fish list for the virtual desktop, not a separate simulation per monitor.
- If a display change keeps a monitor's name and pixel size, that monitor's scenery and bubbles are kept. Fish positions shift with a monitor that is still there.

## Technology

| Piece | Role |
| --- | --- |
| Python 3.14 | Language for the saver and the Windows build |
| pygame-ce 2.5.8 | Window, surfaces, image scaling, and the frame clock |
| Tkinter | Aquarium Settings dialog, from the Python standard library |
| Win32 via ctypes | Monitors, DPI awareness, preview embedding, and the owned settings window |
| PyInstaller 6.22.3 | Builds the single-file `Aquarium.scr` |

Runtime and build pins live in the repository root: `requirements.txt` and `requirements-build.txt`.

## In this directory

```text
main.py                 screensaver entry point
engine.py               school, panes, and the frame
fish.py                 steering, facing, and sprite playback
species.py              the ten species
scenery.py              reef picture, including the mirrored copy
bubbles.py              emitters and rising bubbles
layout.py               monitor rectangles and the shared water
settings.py             JSON settings under LocalAppData
settings_dialog.py      Aquarium Settings window
resources.py            asset folder for source runs and the packaged file
assets/                 reef picture and sprite sheets
```

Tests for the saver are in `windows/tests/`. The Windows host shared with future savers is `windows/host/`.

## Measured performance

These figures are from one Windows 11 PC, Python 3.14.7, and pygame-ce 2.5.8, after the frame-rate, clear, and crevice-cache changes. The school used the defaults: population 26, speed 1, bubble density 1, scenery on. Fish were moved forward in simulation before timing so most of them were on screen.

| Run | FPS | CPU, one core | Working set |
| --- | --- | --- | --- |
| Hidden 2560×1440, 60 cap, 3 s | 61.1 | 7.4% | 117 → 126 MB |
| Hidden 2560×1440, 30 cap, 3 s | 30.0 | 4.2% | same process, already near 134 MB |
| Hidden 2560×1440 plus 1920×1080, 60 cap | 61.0 | 7.1% | flat at 149 MB for that sample |
| Hidden 320×240, 60 cap | 61.0 | 1.6% | flat at 111 MB for that sample |
| Hidden 2560×1440, 60 cap, 3 min | 60.9 | 8.5% | 111, 172, 305, 337, 383, 415 MB at 30 s steps |
| Full-screen primary 2560×1440, 60 cap, 12 s | 60.8 | 13.5% | see below |

Unpaced work on the hidden 2560×1440 window was about 0.30 ms to update and 0.84 ms to draw. The first crevice scan took 0.051 s. The second monitor's lookup of the same source took under 0.001 s.

30 FPS used about 4.2% of one core against 7.4% at 60 on the short hidden 1440p runs. Both held their caps. The pictures and the time-based swimming are the same. 30 FPS shows those positions less often.

Limits of this measurement:

- The hidden window's present cost was about 0 ms, so those runs do not include waiting for the display.
- The full-screen sample ran in the same process after the 3 minute hidden run. Its 60.8 FPS and 13.5% CPU are for those 12 seconds. Its working set, about 358 MB with a process peak of 431 MB, is not a cold start.
- Over 3 minutes the hidden working set was still rising at the end. Tilted sprites are cached up to 36 angles per fish, and that cache was not part of this change. A multi-hour idle was not measured.
- The packaged `Aquarium.scr` was not the process under test. The timings are from the source run.
