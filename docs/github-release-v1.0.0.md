# Aquarium 1.0.0

First public release of an original, retro-inspired Windows aquarium screensaver.

## File

`Aquarium.scr` is a single 64-bit executable. It is not Authenticode-signed. Windows may report an unknown publisher. Check the SHA-256 digest before copying it to `C:\Windows\System32`:

```text
4dab9b54df229a895d602d43d9c3c3b5e92410dcea0e778e464ef9101ad973dc  Aquarium.scr
```

```powershell
Get-FileHash -Algorithm SHA256 .\Aquarium.scr
```

The file built for this release is 27,927,972 bytes.

## Install

1. Confirm the checksum.
2. Copy `Aquarium.scr` to `C:\Windows\System32`.
3. Open screensaver settings (`control desk.cpl,,@screensaver`) and choose **Aquarium**.
4. Use **Settings** for population, speed, bubbles, scenery, and species.

Opening the file with no arguments opens settings. Windows uses `/s` to run the saver.

## Uninstall

Set the Windows screensaver to **(None)**, then delete only `C:\Windows\System32\Aquarium.scr`. Saved options remain in `%LOCALAPPDATA%\Screensavers\Aquarium` until you delete that folder.

## This version

- Ten species on a shared reef, with fish that cross monitors without turning around at the seam.
- Each monitor draws its own scaled reef. Alternating monitors mirror the scenery and the bubble sources. Fish are not mirrored.
- Settings dialog for `/c` and for a double-click of the `.scr` file. Preview via `/p`.
- No separate Python install is required to run the screensaver.

There is no macOS build in 1.0.0. Installation is a manual copy, not an MSI. Details and limitations are in `docs/installing.md`.
