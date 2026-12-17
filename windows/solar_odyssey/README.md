# Solar Odyssey

Real-time 3D solar system journey screensaver for 64-bit Windows. The camera is the viewer: there is no ship, cockpit, or on-screen interface. Sizes and distances are compressed for the flight. This is not a scale model of the solar system.

Monitor positions come from the shared Windows host in `windows/host`. That host is unchanged. This saver opens its own OpenGL window because the picture is drawn on the GPU.

## Technology

| Piece | Role |
| --- | --- |
| Python 3.14 | Language for the saver |
| pygame-ce | Window management and input |
| ModernGL | GPU-accelerated rendering |
| GLSL | Shaders |
| NumPy | 3D mathematics |
| PyInstaller | Eventual single-file Windows `.scr` distribution |

Versions in the Python 3.14.7 environment where a standalone ModernGL context opened:

| Package | Version | Pin file |
| --- | --- | --- |
| pygame-ce | 2.5.8 | repository [`requirements.txt`](../../requirements.txt) |
| moderngl | 5.13.0 | [`requirements.txt`](requirements.txt) in this directory |
| glcontext | 3.2.0 | [`requirements.txt`](requirements.txt) in this directory |
| numpy | 2.5.5 | [`requirements.txt`](requirements.txt) in this directory |
| PyInstaller | 6.22.3 | repository [`requirements-build.txt`](../../requirements-build.txt) |

`glcontext` is the backend ModernGL uses to create the OpenGL context. Install the repository runtime first, then this directory's `requirements.txt`. Building from source for the Windows savers is in [docs/developing.md](../../docs/developing.md).

## Layout

```text
assets/planets/     Solar System Scope planet maps
assets/moons/       Moon map plus NASA/JPL moon maps
assets/rings/       Saturn ring texture
assets/manifest.json
shaders/            GLSL sources
tests/              tests for this saver
screenshots/        captures for the catalog
requirements.txt    verified ModernGL, glcontext, and NumPy pins
ASSET_CREDITS.md    texture licenses and credits
```

Texture licenses are in [ASSET_CREDITS.md](ASSET_CREDITS.md). Filenames, dimensions, source URLs, credits, and SHA-256 checksums are in [assets/manifest.json](assets/manifest.json).

## Run

From the repository root, with the virtual environment installed:

```text
python windows/solar_odyssey/main.py
```

Escape closes it. The default flight is about twelve minutes and then begins again from wherever the planets have moved.

```text
python windows/solar_odyssey/main.py --destination saturn
python windows/solar_odyssey/main.py --speed 20
python windows/solar_odyssey/main.py --fps 30
python windows/solar_odyssey/main.py --all-monitors
```

`--destination` is one of `sun`, `mercury`, `venus`, `earth`, `mars`, `belt`, `jupiter`, `saturn`, `uranus`, `neptune`. `--all-monitors` covers the virtual desktop with one OpenGL context and one shared camera. `--capture` writes the stills in `screenshots/`. `--record` writes `screenshots/preview.mp4`, thirty seconds of the same renderer at 1280×720. That command uses the `imageio-ffmpeg` package, which is not part of the screensaver runtime. `--benchmark` times offscreen frames at 2560×1440 and at a two-monitor layout.
