# Snowfall

Original dynamic winter weather screensaver for 64-bit Windows. A blue-hour evergreen landscape gathers snow as the storm builds. Flakes keep falling after the ground reaches its deepest cover.

The scene reuses the shared Windows host in `windows/host` for the development window and the frame loop. Aquarium is a separate saver.

## Run

From the repository root, with the existing virtual environment:

```powershell
.venv\Scripts\python.exe windows\snowfall\main.py
```

Escape closes the window. The cursor stays hidden until the process exits.

```powershell
.venv\Scripts\python.exe windows\snowfall\main.py --time 120
.venv\Scripts\python.exe windows\snowfall\main.py --rate 20
.venv\Scripts\python.exe windows\snowfall\main.py --fps 30
```

`--time` opens the storm at that many seconds. `--rate` multiplies the weather clock. Flakes keep real-time speed. `--fps` accepts 30 or 60. `--seed` repeats the same flakes. These switches are for development. Windows installation and packaging are not implemented.

## Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s windows\snowfall\tests -v
```

## In this directory

```text
main.py            development entry point
scene.py           frame loop for the scene
weather.py         storm clock and snowpack depth
snow.py            flake motion and sprites
accumulation.py    masked ground and branch snow
atmosphere.py      sky grading and haze
constants.py       tunable rates and caps
resources.py       asset paths
assets/            landscapes, masks, and the snow texture
tests/             progression, motion, accumulation, and time step
screenshots/       rendered stills
```

The opening landscape stays in place. Moderate and heavy plates are revealed through the ground and vegetation masks. The reveal-order mask fills hollows before the banks rise. The sky mask darkens that sky only.
