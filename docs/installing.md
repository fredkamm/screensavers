# Installing Aquarium

Aquarium 1.0.0 is a Windows screensaver file named `Aquarium.scr`. Windows runs that file. You do not install Python to use it.

The file in this release is not Authenticode-signed. Windows may say the publisher is unknown. Compare the SHA-256 checksum before you copy it into a system directory.

## System requirements

- 64-bit Windows 10 or Windows 11.
- A display Windows reports as an active monitor. More than one monitor is supported.
- No separate Python install for the screensaver itself.

The development tools are a different setup. They are described in [Developing](developing.md).

## Download

Obtain `Aquarium.scr` from the v1.0.0 release assets, then confirm the checksum published with that release:

```text
4dab9b54df229a895d602d43d9c3c3b5e92410dcea0e778e464ef9101ad973dc  Aquarium.scr
```

The same digest is stored in [`checksums/Aquarium.scr.sha256`](../checksums/Aquarium.scr.sha256) for the file built in this repository. A later rebuild produces a different file and a different digest.

In PowerShell, from the folder that contains `Aquarium.scr`:

```powershell
Get-FileHash -Algorithm SHA256 .\Aquarium.scr
```

The `Hash` value must match the digest above, character for character.

## Install

1. Copy `Aquarium.scr` to `C:\Windows\System32`. Windows asks for administrator approval because that folder is shared by every user.
2. Open screensaver settings:
   - Settings, Personalization, Lock screen, Screen saver, or
   - `Win+R`, then `control desk.cpl,,@screensaver`.
3. In **Screen saver**, choose **Aquarium**.
4. Choose **Settings** to open Aquarium Settings. OK saves. Cancel discards the form. Reset to Defaults fills the form with the built-in values and does not save until you choose OK.
5. Use **Preview** if you want the small preview, then **Apply** or **OK**.

Copy only `Aquarium.scr`. Do not copy anything else into `System32`.

Opening `Aquarium.scr` by itself, with no arguments, opens Aquarium Settings. It does not start the full-screen saver. Windows starts the saver with `/s` after you select it and the wait time elapses, or when you choose Preview in the classic dialog for a full preview.

## Settings

Aquarium Settings controls:

| Setting | Range | Default |
| --- | --- | --- |
| Fish population | 0–40 | 26 |
| Swimming speed | 0.5–2.0 | 1.0 |
| Bubble density | 0–2.0 | 1.0 |
| Frame rate | 30 or 60 | 60 |
| Show reef scenery | on or off | on |
| Each species | on or off | on |

A saved population is used as entered. On a larger desktop, the first run with no saved file sizes the default school from the combined monitor area, still inside 0–40. At most one Blacktip Reef Shark and one Blue-Spotted Stingray are shown. Each other species is limited to four fish. Those species limits can make the visible school smaller than the population number.

Settings are stored per Windows user at:

```text
%LOCALAPPDATA%\Screensavers\Aquarium\settings.json
```

That file is outside the screensaver executable. Deleting `Aquarium.scr` does not delete it. A missing or unreadable file falls back to the defaults above. A file written before frame rate was saved still loads, and the frame rate stays 60 until you save again.

## Uninstall

1. Open the same Screen saver dialog.
2. Set **Screen saver** to **(None)** and choose **Apply**. This stops Windows from launching Aquarium.
3. Delete `C:\Windows\System32\Aquarium.scr` only. Leave every other file in that folder alone.
4. If you also want the saved options removed, delete the folder `%LOCALAPPDATA%\Screensavers\Aquarium`.

This project does not write screensaver registry values of its own. Choosing another screensaver, or (None), is the Windows setting to change. There is no separate uninstaller.

## Known limitations

- The executable is unsigned.
- Only 64-bit Windows is supported. There is no macOS build in 1.0.0.
- There is no MSI or setup wizard. Installation is the copy described above.
- The first launch of a mode unpacks the program into a temporary folder, so a cold start is slower than a later launch in the same session.
- The packaged file has no console window. An argument Windows cannot use ends the process with exit code 1 and no message.
- `/a`, the password switch, is accepted and ignored. Windows keeps its own secure-desktop password prompt. Aquarium does not lock the workstation.
- The preview window inside Screen Saver Settings is not given the larger school used for a big multi-monitor desktop.
- Changing monitors while the saver is running keeps the current school size. It rebuilds scenery when a display's size changes and moves fish with a monitor that is still connected.
- Reef pictures alternate between the original artwork and a horizontal mirror, ordered from left to right and then top to bottom. Fish are not mirrored.
- Bubble density `0` turns bubbles off. Scenery can be hidden. Fish still use the water in front of the hidden reef.
