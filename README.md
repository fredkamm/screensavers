# Screensavers

Original screensavers for the desktop. Pick a system below, then a saver. Each entry has a picture, a short description, what it does, a direct release-asset download, and a link to its own documentation.

No GitHub release is published yet, so this catalog has no download to offer. A download line becomes a link only after that file exists on a release. The asset address is:

`https://github.com/fredkamm/screensavers/releases/download/<tag>/<filename>`

## Windows

### Aquarium

![Aquarium screensaver, reef with fish and bubbles](windows/aquarium/screenshot.png)

A quiet, retro-inspired reef. Painted coral, ten kinds of fish, and bubbles, full screen when the computer is idle.

- Ten species, with population, speed, bubbles, scenery, frame rate (60 or 30), and per-species switches
- One school across every monitor, fish keeping their course across the seams
- Each display draws its own reef; alternating monitors mirror the scenery, not the fish

**Download.** Not available. v1.0.0 has not been published, so there is no `Aquarium.scr` asset to link yet.

**Documentation.** [Aquarium](windows/aquarium/README.md) · [Install](docs/installing.md)

## macOS

No macOS screensaver yet. Add one as a `###` section under this heading when it has a build.

## Adding a screensaver

Copy the Aquarium block under the matching operating system. Fill it in this order:

1. **Screenshot.** Add a real PNG beside that saver and embed it. Leave the “none yet” line until the file exists. Do not link a missing image.
2. **Description.** One or two sentences for someone choosing a screensaver.
3. **Features.** A short list of what that saver actually does.
4. **Download.** Link straight at the release asset, `https://github.com/fredkamm/screensavers/releases/download/<tag>/<filename>`. Until that tag exists, say the download is not available and do not present the URL as a current download.
5. **Documentation.** Link to that saver’s own `README.md`.

Put Windows savers under `windows/<name>/` and a future Mac saver under `macos/<name>/`. Shared Windows host code stays in `windows/host/`.
