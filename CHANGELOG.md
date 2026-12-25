# Changelog

All notable changes to FunkStation. Format based on Keep a Changelog.
Versions use `MAJOR.MINOR.PATCH` with an alpha/beta suffix while pre-release.

## [0.1.0-alpha] - 2026-12-24

First public alpha. Built and tested on 2026-12-23 on one QEMU x86-64-v3 VM;
published 2026-12-24.

### Added

- **Gaming Mode frontend bridge** (`funkstation/lib/funkstation/frontend.py`):
  generates `/userdata/system/configs/emulationstation/es_systems_custom.cfg`
  with exactly six systems: **FNF Mods, FNF Engines, Recently Played,
  Favourites, Collections, Other Games** (Batocera's `ports` system renamed).
  Writes token files and `gamelist.xml` for each system, merges
  `es_settings.cfg` (theme set, empty systems, and clears Batocera's own
  auto/custom collection systems so only six entries appear), adopts
  EmulationStation-side favourite toggles, and adds the *Desktop Mode* port only
  when the KDE rootfs is installed.
- **FunkEngine** (`funkstation/lib/funkengine/main.py`): original rhythm engine
  with song select, four-key gameplay (D/F/J/K or arrow keys), SICK/GOOD/OK/BAD
  judgements, combo, life bar, accuracy, ranks D to S+, results screen, best
  score save per mod and song, pause/stop with Esc, fullscreen scaled to the
  desktop resolution, and bundled original hit/miss sounds.
- **Neon Pulse demo mod** (`funkstation/builtin-mods/neon-pulse`): original
  instrumental, two charts (Normal, Hard, 190 notes each), cover art, pack
  manifest. Seeded once on first run.
- **Mod library**: import from ZIP or folder with archive safety checks (no
  path traversal, no absolute paths, no symlinks, size/count/ratio limits,
  modes stripped), metadata edit, cover replacement, favourites, collections,
  versions with selection, SHA-256 verify, repair from cached source, uninstall
  with saves kept by default, launch history.
- **Engine manager**: seven data-only adapter manifests (`funkengine`,
  `psych-engine`, `psych-engine-ek`, `kade-engine`, `leather-engine`,
  `codename-engine`, `v-slice`), install from a user-supplied engine ZIP
  (executable check at the declared path), uninstall, per-mod engine launch
  with isolated HOME/save directory.
- **Themes**: `funkstation-neon`, `sunset-pink`, `electric-cyan`; data-only
  theme validation and import; EmulationStation theme rendering with
  per-system logos, game list and metadata panels; boot logo copy.
- **Menu music**: original `Neon Circuit` track, playlist management, five
  preset slots, mpv-backed daemon and command line; game launch suspends and
  resumes menu music.
- **GameBanana client**: browse, search, mod info (files, MD5, screenshots,
  credits), rate-limited download with domain allow-list and MD5 check,
  optional import; plain-text HTML conversion.
- **Desktop Mode assets**: KDE Plasma Arch rootfs installer script
  (`funkstation desktop install`), launcher and exit scripts from the verified
  proof of concept, F1 dispatcher (`fs-f1.sh`) and boot hook (`fs-boot.sh`).
- **Maintenance**: tar.gz backups (configuration or full), restore with
  pre-restore backup, recover (rebuild index, verify, re-apply theme and
  frontend), self-check against `app-manifest.json`, diagnostics report.
- **CLI** (`funkstation`) with groups: `mods`, `collections`, `versions`,
  `engines`, `music`, `gamebanana`, `themes`, `desktop`, `backup`, `frontend`,
  `doctor`, `selfcheck`, `recover`, `first-run`, `sync`, `status`.
- **Assets**: original backgrounds, system logos, covers, startup art, boot
  video (7 s H.264), boot logo, DejaVu fonts (with licence).
- **Tests**: 35 unit tests in `tests/test_funkstation.py` (all pass on the
  Windows host, 1 skipped because symlinks need Administrator).
- **Documentation**: README, INSTALLATION, BUILDING, CONTRIBUTING, SECURITY,
  ACKNOWLEDGEMENTS, docs/*, issue templates, CI workflow, reports.

### Changed

- EmulationStation now loads the generated `funkstation` theme set.
- Archive extraction keeps a single top-level `data/` or `assets/` folder, so
  Psych Engine mods that contain only `data/` are detected correctly.

### Fixed during the alpha test

- `engines.py`: missing `os` import when installing an engine archive.
- `music.py`: clear error on systems without UNIX sockets instead of a crash.
- `launcher.py`: unknown mod id now raises a launch error (clean message in
  EmulationStation instead of a traceback).
- `themes.py`: user theme import failed because validation checked the
  temporary staging folder name.
- `funkengine`: missing `miss_sound` attribute; game window rendered at
  1280x720 in the corner of a 1920x1080 screen (now fullscreen scaled);
  results screen layout overlaps.

### Verified after publication (2026-12-24)

- Release qcow2 firmware boot in QEMU: BIOS (SeaBIOS) and UEFI (OVMF 2025.02,
  4 MB pflash code + `OVMF_VARS_4M.fd` template) reached EmulationStation with the
  FunkStation theme; `funkstation selfcheck` OK; clean poweroff; image SHA-256
  unchanged. Docs and evidence only; no app code or assets changed.
- QEMU display requirement documented: the frontend needs a GL-capable display
  (`virtio-vga-gl` with `-display gtk,gl=on` or `egl-headless`); non-GL
  `virtio-vga` stops at labwc without an EGL renderer.

### Not included yet

See [KNOWN-ISSUES.md](KNOWN-ISSUES.md) and [docs/ROADMAP.md](docs/ROADMAP.md).
Baseline x86-64, ARM64/Raspberry Pi 3, real external engine launching,
GameBanana live verification, updates and hardware recovery are not part of
this alpha.
