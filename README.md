# FunkStation

**A bootable Batocera 44-based gaming system for Friday Night Funkin' mods.**
FunkStation turns a PC into a couch-friendly FNF console: a six-entry EmulationStation
carousel, an original rhythm engine with a bundled demo mod, a mod library with
favourites, collections and versions, a data-only theme system, a GameBanana
browser and an optional KDE Plasma Desktop Mode.

**Version:** `0.1.0-alpha` (first public alpha, 2026-12-23)
**Cost so far:** £0.00. See [COST-REPORT.md](COST-REPORT.md).

> **Alpha status.** FunkStation is tested in one QEMU virtual machine (x86-64-v3
> Batocera 44 base, software CPU, virtual GPU and virtual sound card). It is not
> tested on physical hardware. Read [KNOWN-ISSUES.md](KNOWN-ISSUES.md) and
> [TEST-REPORT.md](TEST-REPORT.md) before you install it.

---

## What it is

| Part | What it does |
| --- | --- |
| **Gaming Mode** | Batocera 44 boots straight into EmulationStation. FunkStation replaces the system list with six entries: **FNF Mods, FNF Engines, Recently Played, Favourites, Collections, Other Games**. |
| **FunkEngine** | Original open rhythm engine written in Python with the bundled pygame-ce runtime. It plays **FunkPack** mods (JSON charts, original audio and artwork). A demo mod, **Neon Pulse**, is bundled. |
| **Mod library** | Import ZIP archives or folders, edit metadata, pick versions, verify files, repair from the cached archive, uninstall (saves are kept by default), favourites and collections. |
| **Engine manager** | Seven engine adapters as data-only JSON files. FunkEngine is built in. Psych Engine, Psych Engine EK, Kade Engine, Leather Engine, Codename Engine and V-Slice are *adapter only – not verified*: you install them from your own archive. |
| **Themes** | Three built-in data-only themes (`funkstation-neon`, `sunset-pink`, `electric-cyan`), user theme import and validation. Each theme renders the EmulationStation theme, the boot logo and the startup art. |
| **Menu music** | Built-in original track `Neon Circuit`, playlists, five preset instrumental slots and a small player daemon (mpv). |
| **GameBanana** | Browse, search, read mod info, download a mod ZIP from GameBanana and import it. |
| **Desktop Mode** | Optional KDE Plasma Wayland desktop in an Arch Linux rootfs, started inside Gaming Mode's compositor. Install it with `funkstation desktop install`. |
| **Maintenance** | Backups, restore, recover, self-check against a SHA-256 manifest, diagnostics, boot hook and F1 dispatcher. |

No copyrighted Friday Night Funkin' assets, music, charts or engine binaries are
included. Everything shipped is original FunkStation work or free, permissively
licensed third-party software listed in [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md).

## What is verified, and what is not

**Verified in the test VM (see `evidence/screenshots/` and `TEST-REPORT.md`):**

- Batocera boots, the boot hook runs first-run/sync and EmulationStation shows
  the FunkStation theme and the FunkStation systems.
- FNF Engines list shows seven engine adapters with metadata and compatibility
  status; built-in FunkEngine is marked installed, the others "adapter only".
- Selecting **FunkEngine 0.1.0** in FNF Engines launches the bundled demo mod
  Neon Pulse: song select, gameplay, results, best-score save, exit code 0,
  return to EmulationStation.
- The mod record becomes `launched`, the play count and last-played time update,
  and the mod appears in Recently Played.
- `funkstation selfcheck` reports 77 app files match the manifest and the demo
  mod payload is intact.
- The QEMU virtual sound card captured non-silent audio, including during
  gameplay (`evidence/audio-capture-summary.txt`).
- The joined **release qcow2** (same SHA-256 as the uploaded parts) was
  booted in QEMU in snapshot mode: the boot hook ran, EmulationStation showed the FunkStation
  carousel, `funkstation selfcheck` passed, and the file checksum did not
  change (`evidence/screenshots/08-release-qcow2-boot.png`,
  `evidence/vm-logs/release-qcow2-boot-check.txt`).
- The same release qcow2 boots through **normal BIOS and UEFI firmware** in
  QEMU (SeaBIOS q35, and OVMF 2025.02 with 4 MB pflash code +
  `OVMF_VARS_4M.fd` template), with no `-kernel`/`-initrd`: both reached EmulationStation with
  the FunkStation theme, `funkstation selfcheck` passed, the guest powered off
  cleanly and the image SHA-256 was unchanged
  (`evidence/screenshots/09-release-qcow2-bios-boot.png`,
  `evidence/screenshots/10-release-qcow2-uefi-boot.png`,
  `evidence/vm-logs/release-qcow2-bios-boot-check.txt`,
  `evidence/vm-logs/release-qcow2-uefi-boot-check.txt`). The QEMU command
  needs a GL-capable display (`virtio-vga-gl` with `-display gtk,gl=on` or
  `-display egl-headless`); VNC cannot show the GL screen.

**Not verified (honest list):**

- Physical hardware (real GPU, sound card, HDMI audio, controllers, TV).
- Baseline x86-64 (non-v3) CPUs, ARM64 and Raspberry Pi 3.
- Boot splash video (`splash.mp4`) playback and startup animation timing (the Batocera and FunkStation startup splash screens were seen during a non-GL UEFI probe: `evidence/screenshots/12-uefi-boot-splash-nongl.png`).
- A separate FNF Mods list screenshot after the final frontend fix (the game list
  with Neon Pulse was seen in the grouped test run; the final screenshots show
  the FNF Engines list).
- Launching external engines (no third-party engine binaries are bundled) and
  launching real Psych Engine / Codename Engine mods.
- Live GameBanana requests (the client is tested with a fake transport only).
- Menu music playback through the mpv daemon, and Desktop Mode installation in
  the Alpha VM (Desktop Mode was proven in an earlier proof-of-concept VM, see
  `poc/kde-labwc/RESULT.md`; the installer script itself is untested end to end).
- Physical BIOS/UEFI firmware (BIOS and UEFI boot were tested only in QEMU
  with SeaBIOS and OVMF; Secure Boot on real hardware, other firmware
  implementations and real motherboards were not tested).

## Quick start (from the release image)

1. Download `funkstation-alpha-v0.1.0.qcow2.part-*` from the GitHub release and
   join the parts: `cat funkstation-alpha-v0.1.0.qcow2.part-* > funkstation-alpha-v0.1.0.qcow2`.
2. Check the SHA-256 against `SHA256SUMS`.
3. Boot it in QEMU or convert it to a raw disk and write it to a spare disk
   (20 GB or larger). See [INSTALLATION.md](INSTALLATION.md).
4. Wait for Batocera to finish its first boot, then choose **FNF Engines** →
   **FunkEngine 0.1.0** → **Neon Pulse** → press **Enter**.

## Command line in short

```
funkstation status                 # version, mods, engines, theme, desktop state
funkstation first-run              # seed demo mod, music, theme and frontend files
funkstation sync                   # regenerate EmulationStation files
funkstation mods list|info|import|edit|favourite|uninstall|verify|repair|launch
funkstation collections list|create|add|remove|delete|show
funkstation versions <mod>
funkstation engines adapters|list|info|install|uninstall|demo
funkstation music status|start|stop|play|pause|next|volume|tracks|playlists|import
funkstation gamebanana browse|search|info|download
funkstation themes list|info|apply|validate|import
funkstation desktop status|install|launch|exit
funkstation backup create|list|restore
funkstation doctor | selfcheck | recover
```

The command lives at `/userdata/funkstation/bin/funkstation` on the image.

## Documentation

- [INSTALLATION.md](INSTALLATION.md) — install the image or add FunkStation to an existing Batocera 44.
- [BUILDING.md](BUILDING.md) — build the app, assets, manifest and image.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — how the parts fit together.
- [docs/MODS.md](docs/MODS.md) — FunkPack format and mod import rules.
- [docs/ENGINES.md](docs/ENGINES.md) — engine adapters and how to install an engine.
- [docs/THEMES.md](docs/THEMES.md) — theme format and ES rendering.
- [docs/DESKTOP-MODE.md](docs/DESKTOP-MODE.md) — Desktop Mode design and status.
- [docs/TESTING.md](docs/TESTING.md) — test suite and VM test procedure.
- [docs/ROADMAP.md](docs/ROADMAP.md) — what comes after the alpha.
- [CHANGELOG.md](CHANGELOG.md) · [KNOWN-ISSUES.md](KNOWN-ISSUES.md) · [TEST-REPORT.md](TEST-REPORT.md) · [BUILD-REPORT.md](BUILD-REPORT.md)
- [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)

## Licence

FunkStation's own code, documentation, artwork, music and the Neon Pulse mod are
released under the MIT Licence ([LICENSE](LICENSE)). The Batocera base image and
bundled third-party components keep their own licences; see
[ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md).
