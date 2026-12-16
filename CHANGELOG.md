# Changelog

## 1.0.0

First public release of the Aquarium screensaver for 64-bit Windows.

- Original reef scene with ten species, bubbles, and a shared fish simulation.
- Full-screen saver across the virtual desktop, with each monitor drawing its own reef.
- Fish keep their course across monitor boundaries. Alternating monitors mirror the reef artwork, not the fish.
- Settings for population, swimming speed, bubble density, scenery, and individual species.
- Windows screensaver modes `/s`, `/c`, and `/p`, plus a development launch from Python.
- Standalone `Aquarium.scr` built with PyInstaller. The executable is unsigned.
- Automated tests for arguments, settings, window handling, layout, and multi-monitor arrangements.
