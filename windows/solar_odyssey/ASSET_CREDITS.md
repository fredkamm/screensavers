# Asset credits

Solar Odyssey uses two texture sets. Each set keeps its own terms. A copy of these images, including a packaged screensaver, includes this file and [`assets/manifest.json`](assets/manifest.json).

The manifest lists every file’s name, pixel size, source URL, credit, and the SHA-256 of the bytes as downloaded on 16 December 2026. The files were stored as received: same resolution, same encoding, and, for the Saturn ring, the original alpha channel.

The Milky Way and the star field are drawn by the shaders. They are not a downloaded sky photograph, so they add no further image license.

## Solar System Scope

The planet maps, the Moon map, and the Saturn ring come from the Solar System Scope texture pack:

<https://www.solarsystemscope.com/textures/>

That page distributes the pack under the [Creative Commons Attribution 4.0 International License](https://creativecommons.org/licenses/by/4.0/) (CC BY 4.0). The page says the textures may be used, adapted, and shared for any purpose, including commercially. The site footer identifies the project as developed by [INOVE](http://inove.eu.com) (2019).

Attribution to ship with these files:

> Planet, Moon, and Saturn-ring textures by Solar System Scope (INOVE), licensed under CC BY 4.0. <https://www.solarsystemscope.com/textures/>

If a texture is later changed, keep the attribution and say what changed. Link the license: <https://creativecommons.org/licenses/by/4.0/>.

Solar System Scope describes the maps as equirectangular and based on NASA elevation and imagery. Colors were tuned using photographs from Messenger, Viking, Cassini, and the Hubble Space Telescope, and are slightly more saturated than those photos. Some unmapped areas are filled with fictional terrain. The Earth maps merge geographic data, space photographs, and NASA Blue Marble imagery. The day map shows abundant vegetation and less snow than a high-winter Earth.

| File | Pixels | Alpha |
| --- | --- | --- |
| `assets/planets/2k_sun.jpg` | 2048×1024 | No |
| `assets/planets/2k_mercury.jpg` | 2048×1024 | No |
| `assets/planets/2k_venus_surface.jpg` | 2048×1024 | No |
| `assets/planets/2k_venus_atmosphere.jpg` | 2048×1024 | No |
| `assets/planets/2k_earth_daymap.jpg` | 2048×1024 | No |
| `assets/planets/2k_earth_nightmap.jpg` | 2048×1024 | No |
| `assets/planets/2k_earth_clouds.jpg` | 2048×1024 | No |
| `assets/planets/2k_mars.jpg` | 2048×1024 | No |
| `assets/planets/2k_jupiter.jpg` | 2048×1024 | No |
| `assets/planets/2k_saturn.jpg` | 2048×1024 | No |
| `assets/planets/2k_uranus.jpg` | 2048×1024 | No |
| `assets/planets/2k_neptune.jpg` | 2048×1024 | No |
| `assets/moons/2k_moon.jpg` | 2048×1024 | No |
| `assets/rings/2k_saturn_ring_alpha.png` | 2048×125 | Yes, 8-bit RGBA |

The JPEGs are opaque because that is the published format. The ring file is a PNG with color type 6, so each pixel has an alpha value. Those bytes were not flattened or re-encoded.

## NASA/JPL Solar System Simulator

Phobos, Deimos, Io, Europa, Ganymede, Callisto, Enceladus, and Triton come from the NASA/JPL Solar System Simulator texture catalog:

<https://maps.jpl.nasa.gov/tmaps/>

The JPEG files were downloaded from <https://maps.jpl.nasa.gov/tmaps/pix/> and saved under the local names below. The catalog filename is in the manifest as `source_filename`.

The catalog calls these JPL/Caltech planetary maps, many of them stitched from NASA spacecraft images. It says they are not for scientific analysis: some areas were never imaged, and some maps were enhanced or slightly altered.

These eight files are separate from the Solar System Scope license. They are not CC BY 4.0.

The simulator FAQ says use of the images, including on a web page or in a video, follows the JPL/Caltech image use policy referenced from that page: <https://maps.jpl.nasa.gov/faq.html>. On 16 December 2026 the fetched FAQ told readers to use the policy link in the footer, and that footer did not include the link. Keep the catalog credit with the files.

The site author and manager named on the catalog pages is David Seal. The Io entry lists its creator as Seal.

| Local file | Catalog file | Body | Data | Creator | Owner | Note |
| --- | --- | --- | --- | --- | --- | --- |
| `assets/moons/phobos.jpg` | `mar1kuu2.jpg` | Phobos | Viking | Caltech/JPL/USGS | Caltech/JPL/USGS | Viking images, processed at the USGS. Grayscale. 1440×720. |
| `assets/moons/deimos.jpg` | `mar2kuu2.jpg` | Deimos | Viking | Caltech/JPL/USGS | Caltech/JPL/USGS | Viking images, processed at the USGS. Grayscale. 1440×720. |
| `assets/moons/io.jpg` | `jup1vss2.jpg` | Io | Voyager, Galileo | Seal | JPL/Caltech | Mostly the Caltech/JPL/USGS map, with color from a Galileo global mosaic. 1440×720. |
| `assets/moons/europa.jpg` | `jup2vss2.jpg` | Europa | Voyager | Caltech/JPL/USGS | Caltech/JPL/USGS | Cleaned up Voyager mosaic. 1440×720. |
| `assets/moons/ganymede.jpg` | `jup3vss2.jpg` | Ganymede | Voyager | Caltech/JPL/USGS | Caltech/JPL/USGS | Cleaned up Voyager mosaic. 1440×720. |
| `assets/moons/callisto.jpg` | `jup4vss2.jpg` | Callisto | Voyager | Caltech/JPL/USGS | Caltech/JPL/USGS | Cleaned up Voyager mosaic. 1440×720. |
| `assets/moons/enceladus.jpg` | `sat2vss2.jpg` | Enceladus | Voyager | Caltech/JPL/USGS | Caltech/JPL/USGS | Cleaned up Voyager mosaic. 1440×720. |
| `assets/moons/triton.jpg` | `nep1vuu2.jpg` | Triton | Voyager | Caltech/JPL/USGS | Caltech/JPL/USGS | Limited Voyager imagery stitched by the USGS. The catalog thanks Tammy Becker at the USGS. 1440×720. |

Catalog pages: [Mars](https://maps.jpl.nasa.gov/tmaps/mars.html), [Jupiter](https://maps.jpl.nasa.gov/tmaps/jupiter.html), [Saturn](https://maps.jpl.nasa.gov/tmaps/saturn.html), [Neptune](https://maps.jpl.nasa.gov/tmaps/neptune.html). The measured sizes match the 1440×720 listed there.

## Distributing the assets

Include this credit file and `assets/manifest.json` with the images. Keep the Solar System Scope attribution and the CC BY 4.0 link on that set. Keep the NASA, JPL, Caltech, and USGS credits on the simulator moon maps. Do not place both sets under one license.
