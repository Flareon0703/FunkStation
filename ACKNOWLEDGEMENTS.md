# Acknowledgements

FunkStation stands on free software and on the work of the Batocera and
Friday Night Funkin' community. FunkStation is not affiliated with or endorsed
by The Funkin' Crew or Batocera.

## Base system and runtime

| Component | Licence | Use in FunkStation |
| --- | --- | --- |
| [Batocera Linux](https://batocera.org/) 44 (x86-64-v3 image) | GPL-2.0 and others per component | Gaming Mode base image, EmulationStation, labwc, PipeWire, mpv, ffmpeg, Python 3.14 |
| [EmulationStation](https://github.com/batocera-linux/batocera-emulationstation) (Batocera fork) | MIT / GPL components | Frontend, theme format (`theme.xml`, formatVersion 4 elements used by FunkStation) |
| [pygame-ce](https://pyga.me/) 2.5.8 (cp314 manylinux wheel) | LGPL-2.1 | Bundled Python runtime for FunkEngine (`funkstation/vendor/`) |
| [DejaVu Fonts](https://dejavu-fonts.github.io/) 2.37 | Bitstream Vera / DejaVu licence (`funkstation/assets/fonts/LICENSE-DejaVu.txt`) | Theme and FunkEngine fonts |
| [Arch Linux](https://archlinux.org/) packages (plasma-desktop, kwin, plasma-workspace, breeze, konsole, dolphin, falkon, ...) | Various free licences | Downloaded by the user's `funkstation desktop install`; not in the repository or image |
| QEMU 11.2.0 | GPL-2.0 | Local test virtual machine (not redistributed) |
| Pillow, imageio-ffmpeg, Python | HPND / MIT / PSF | Build tools only (not redistributed) |

## Rhythm game ecosystem (adapters only — nothing bundled)

FunkStation ships **data-only adapter manifests** for these engines and mod
formats. No engine binary, chart, song or sprite from them is included.

- **Friday Night Funkin'** by The Funkin' Crew (Apache-2.0 for the original
  game code; the game's music, art and other assets are proprietary and may
  not be redistributed; not included).
- **Psych Engine** (`psych-engine`) and **Psych Engine EK** (`psych-engine-ek`).
- **Kade Engine** (`kade-engine`).
- **Leather Engine** (`leather-engine`).
- **Codename Engine** (`codename-engine`).
- **V-Slice / FNF 0.3+** (`v-slice`) — research only in this alpha.

Users install these engines from their own archives and must follow each
engine's licence and the rules for the mods they use.

## Websites and references

- [GameBanana](https://gamebanana.com/) public API — used by the optional,
  user-initiated mod browser. FunkStation is not affiliated with GameBanana.
- Batocera wiki and theme documentation — format reference for the generated
  EmulationStation theme.
- The Batocera "Carbon" theme (CC-BY-NC-SA) was studied for element names
  only; none of its art or XML is shipped.

## Original FunkStation work

All FunkStation artwork (backgrounds, logos, covers, startup art, boot logo),
the boot video, the Neon Pulse demo mod (instrumental, charts, cover), the Neon
Circuit menu track, all code in `funkstation/` and all documentation are
original work released under the MIT Licence. They were generated with
scripts in `tools/build_assets.py`.

## Licence scope

FunkStation's MIT Licence (`LICENSE`) covers FunkStation's original work: the
Python application in `funkstation/lib`, the scripts in `funkstation/bin` and
`funkstation/scripts`, the adapter manifests, the FunkStation themes and
artwork, the Neon Pulse demo mod, the Neon Circuit and Neon Pulse music, and
the documentation.

It does **not** cover:

- The Batocera base image and the software inside it (Batocera Linux,
  EmulationStation, KDE Plasma, Arch packages, mpv, ffmpeg and others). Those
  keep their own licences (see the table above).
- pygame-ce (LGPL-2.1), bundled in `funkstation/vendor/site-packages`.
- The DejaVu fonts (Bitstream Vera / DejaVu licence), bundled in
  `funkstation/assets/fonts` with their licence text.
- Third-party FNF engines and mods. FunkStation does not ship them.
