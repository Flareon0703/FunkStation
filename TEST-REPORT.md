# FunkStation — Test Report

**Date:** 2026-12-23
**Update:** 2026-12-24 — release image firmware (BIOS and UEFI) boot checks added (sections 2.9 and 2.10).
**Version:** 0.1.0-alpha
**Environments:**
- Host: Windows 11, Python 3.12.10, pygame-ce 2.5.8 (unit tests).
- Guest: QEMU 11.2.0 VM (TCG, 2 vCPU, 3 GB RAM, virtio-vga-gl on the host
  GPU with `egl-headless`, virtio HDA audio captured to WAV), booted from the
  Batocera 44 x86-64-v3 disk after FunkStation was deployed.

Status values: PASSED, FAILED, PARTIAL, NOT TESTED.

## 1. Unit tests (host)

Command: `python -m unittest discover -s tests`

Result: **35 tests ran, OK (1 skipped)** in 129 s. Skipped test:
`ArchiveTests.test_copy_tree_safe_rejects_symlink` — creating a symlink on
Windows needs Administrator rights.

| Class | Tests | Result | Covers |
| --- | --- | --- | --- |
| ArchiveTests | 6 (+1 skipped) | PASSED | path traversal, absolute paths, symlinks, size/count limits, modes, root stripping |
| LibraryTests | 6 | PASSED | ZIP import, FunkPack detection, Psych layout detection, seeding, favourites, collections, uninstall keeps saves, versions, verify, repair, edit, unknown layout |
| EngineTests | 3 | PASSED | 7 adapters, builtin engine, external engine archive install/uninstall, refusal without engine, adapter validation |
| ThemeAndFrontendTests | 6 | PASSED | builtin themes valid, apply + ES settings, splash logo copy, invalid theme rejection, user theme import, 6-system XML order, gamelists, recent sort, ES favourite merge, Desktop Mode port toggle, es-play refusal |
| MusicTests | 3 | PASSED | defaults, presets, playlists, import, queue, status without daemon |
| GameBananaTests | 2 | PASSED | browse/search/profile mapping with fake transport, insecure URL dropped, private mod error, HTML to text |
| MaintenanceTests | 1 | PASSED | backup (full), list, restore, pre-restore backup, path checks, recover, diagnostics, selfcheck |
| FunkEngineTests | 4 | PASSED | pack/chart load, path escape rejection, judge windows, ranks, headless full playthrough (all SICK, 100 %, new best, save), misses and partial hits |
| CliTests | 2 | PASSED | `first-run`, `status`, `mods list/info/verify`, `engines list/adapters`, `themes list`, `doctor`, `sync`, favourite, collections, versions, error exit code, backup |

Bugs found by the tests and fixed on the same day: missing `os` import in
`engines.py`; UNIX-socket crash in `music.py` on Windows; unknown mod id raised
`LibraryError` instead of `LaunchError`; theme import failed validation because
of the staging folder name; missing `miss_sound` attribute in FunkEngine;
single top-level `data/` folder was stripped before Psych Engine detection;
`tar.extractall` deprecation warning in `maintenance.py`.

## 2. VM test (x86-64-v3, QEMU TCG)

### 2.1 Boot and first run — PASSED

- VM booted (slow under TCG, about 13 minutes to EmulationStation).
- Boot hook `/userdata/system/custom.sh` → `fs-boot.sh`:
  `evidence/vm-logs/boot.log` shows `F1 dispatcher mounted`,
  `Library, engine and EmulationStation files synchronised.`
- `funkstation first-run`: seeded `neon-pulse`, 1 mod, engine `funkengine`,
  theme `funkstation-neon`.
- EmulationStation used the `funkstation` theme set and showed the
  FunkStation splash, then the carousel. `es_settings.cfg` contains
  `ThemeSet=funkstation`, `LoadEmptySystems=true`,
  `CollectionSystemsAuto=""`, `CollectionSystemsCustom=""`.

### 2.2 Gaming Mode carousel — PASSED

- First screenshots showed a 7th entry ("FUNKSTATION", 0 games) because
  Batocera adds its own collection systems. After clearing
  `CollectionSystemsAuto` / `CollectionSystemsCustom` and restarting
  EmulationStation, the carousel showed the FunkStation entries only:
  **FNF ENGINES, FNF MODS, COLLECTIONS, FAVOURITES, RECENTLY PLAYED, OTHER
  GAMES** (EmulationStation sorts them alphabetically; the generated
  `es_systems_custom.cfg` lists them in the planned order: fnfmods, fnfengines,
  funkrecent, funkfavourites, funkcollections, ports).
- Each system showed its own logo (`evidence/screenshots/01-gaming-mode-carousel.png`).
- Note: an earlier version shared `<group>funkstation</group>` across systems,
  which made Batocera merge them into one list; the group tag was removed.

### 2.3 FNF Engines list and theme — PASSED

- `evidence/screenshots/02-fnf-engines-list.png`: seven adapters listed
  (Codename Engine rc4, FunkEngine 0.1.0, Kade Engine 1.8, Leather Engine
  0.4.2, Psych Engine 1.0.4, Psych Engine EK 0.4.6, V-Slice 0.3.x), top-left
  FNF Engines logo, cover art, metadata rows and description.
- The metadata rows and description overlapped in the first draft; fixed in
  the theme template and checked in the VM.
- Long engine descriptions clip slightly at the bottom of the description
  panel (cosmetic, see KNOWN-ISSUES.md).

### 2.4 Launch from EmulationStation → FunkEngine — PASSED

Sequence: selected **FunkEngine 0.1.0** in FNF Engines, pressed Enter.

- EmulationStation ran
  `/userdata/funkstation/bin/funkstation es-engine /userdata/roms/fnfengines/funkengine.funkengine`.
- `launch.log`: `launch start mod=neon-pulse version=v1 engine=funkengine ...
  argv=/userdata/funkstation/bin/fs-engine --mod .../mods/neon-pulse/versions/v1/payload --home .../saves/neon-pulse/home --save-dir .../saves/neon-pulse`.
- FunkEngine opened the song-select screen
  (`evidence/screenshots/04-funkengine-song-select.png`) with Neon Pulse and
  Neon Pulse (Hard).
- The first VM run rendered the 1280x720 game in the top-left of the
  1920x1080 screen. `init_display` now uses `FULLSCREEN | SCALED`; the relaunch
  filled the whole screen (screenshots 04–06).
- Enter started Neon Pulse. Gameplay screenshot
  (`evidence/screenshots/05-funkengine-gameplay.png`): score, combo, accuracy,
  misses, falling arrows, receptors. Six real key presses were sent with QEMU
  `sendkey` (left, down, up, right, left, down); the engine registered hits
  (score 252, max combo 2).
- Song end: results screen (`evidence/screenshots/06-funkengine-results-vm.png`):
  score 252, Rank D, Accuracy 0.4 %, Max combo 2, SICK 0 / GOOD 1 / OK 0 /
  BAD 1 / MISS 186, NEW BEST!, "ENTER: song list / ESC: quit to Gaming Mode".
- Best score file created in `/userdata/funkstation/saves/neon-pulse/scores/neon-pulse-neon-pulse.json`
  (copy in `evidence/saves/`).
- Esc returned to EmulationStation; `launch.log`: `launch end mod=neon-pulse
  exit=0`; EmulationStation showed the FNF Engines list again
  (`evidence/screenshots/03-fnf-engines-after-launch.png`).
- Library updated: `Compatibility: launched`, `Play count: 2`,
  `Last played` set, and `neon-pulse.funkrecent` + `gamelist.xml` appeared in
  `/userdata/roms/funkrecent/`.
- The results layout had overlaps (notes-hit text over the total, NEW BEST! over
  the MISS row). Fixed afterwards; checked by a host render with SDL dummy video
  (`evidence/screenshots/07-results-layout-host-render.png`). The final layout
  was **not** re-run in the VM; the VM screenshot 06 shows the earlier layout.

### 2.5 Audio — PARTIAL

- QEMU HDA capture (1140 s, 44.1 kHz stereo): 45 of 57 twenty-second windows
  were non-silent; maximum peak 0.964 full scale. The gameplay window
  (about 560–740 s into the capture) shows peak 0.46–0.89 and RMS 0.10–0.19.
- This proves audio reached the virtual HDA device (boot/menu sounds, engine
  hit/miss sounds, Neon Pulse music). It does **not** test physical speakers,
  HDMI, Bluetooth or menu music via the mpv daemon. Details:
  `evidence/audio-capture-summary.txt`.

### 2.6 Persistence and integrity — PASSED

- The VM was powered off cleanly and rebooted once (reboot 14:50 UTC, 15:50
  CET, `evidence/vm-logs/boot.log`). After the reboot the theme, systems, mod
  and library were still present. The best score file was written by the
  second Neon Pulse run **after** the reboot (15:20 UTC, `evidence/saves/`,
  `evidence/vm-logs/launch.log`) and is in the powered-off image.
- On the VM: `funkstation selfcheck` → `FunkStation self-check: OK`,
  `App files checked: 77 (missing 0, modified 0)`, `Mod neon-pulse: OK`.
  The VM's `app-manifest.json` SHA-256 prefix `7f3ca78c3167dcc8` matched the
  repository file.
- In the same VM session, `funkstation sync` after the code updates kept
  `CollectionSystemsAuto=""` and `CollectionSystemsCustom=""` in
  `es_settings.cfg` (merge, not overwrite).

### 2.7 Not tested in the VM

| Item | Status | Reason |
| --- | --- | --- |
| Separate FNF Mods list screenshot after the group fix | NOT TESTED | The final VM run opened the FNF Engines list; Neon Pulse in an ES game list was seen in the earlier grouped run. The FNF Mods gamelist and token are covered by unit tests. |
| Favourites / Collections / Recently Played **screens** | NOT TESTED (files: PASSED) | Tokens and gamelists verified on disk and in tests; the carousel entries for Favourites/Collections/Recently Played were seen, but their game lists were not opened in the final VM run. |
| External engine install and launch (Psych, Kade, Leather, Codename) | NOT TESTED | No engine archives bundled; adapter only. |
| V-Slice | NOT TESTED | Research only. |
| Menu music daemon (mpv) | NOT TESTED | `funkstation music start` was not exercised in the VM; the boot log and music logs are in `evidence/vm-logs/`. |
| Boot splash video (`splash.mp4`) and startup animation | NOT TESTED | Splash files are in `/userdata/splash`; the Batocera and FunkStation startup splash screens appeared during the non-GL UEFI probe (`12-uefi-boot-splash-nongl.png`), but video playback and timing were not verified. |
| Desktop Mode install / switch in this VM | NOT TESTED | KDE rootfs is not in the alpha image; PoC verified earlier in another VM (`poc/kde-labwc/RESULT.md`). |
| Controller / gamepad | NOT TESTED | Only keyboard via QEMU `sendkey`. |
| GameBanana live network | NOT TESTED | Client verified with a fake transport; the VM had network but live browsing was not run. |
| Other Games ports | NOT TESTED | The ports list was empty (0 games) in the VM; no port scripts were installed. |
| Physical hardware, baseline x86-64, ARM64, Pi 3 | NOT TESTED | No hardware available. |
| Offline mode | NOT TESTED | No network-dependent path was needed for the demo run. |

### 2.8 Release image boot check — PASSED

After the release files were uploaded, the release qcow2 itself (the file with
SHA-256 `bc2844…26c6`, from which the three release parts were split) was
booted in QEMU: TCG, 2 vCPU, 3 GB RAM, `virtio-vga-gl` + `egl-headless`,
`-snapshot` (temporary overlay, the release file was not written), booted with
`-kernel boot/vmlinuz -initrd initrd-poc.gz` (script
`tools/vm-boot-qcow2.sh`). Results:

- Boot hook ran on the release image: guest `boot.log` shows `fs-boot start`,
  `F1 dispatcher mounted`, `Library, engine and EmulationStation files
  synchronised.`, `fs-boot done` at 22:13 UTC (the boot.log from the earlier
  test session was still present, so persistence in the image is intact).
- `funkstation selfcheck` on the guest: `FunkStation self-check: OK`,
  `App files checked: 77 (missing 0, modified 0)`, `Mod neon-pulse: OK`.
- EmulationStation was running (`emulationstation --exit-on-reboot-required
  --resolution 1920 1080 --fullscreen-borderless`). Screenshot
  `evidence/screenshots/08-release-qcow2-boot.png`: FunkStation carousel with
  **FNF ENGINES** selected, `7 GAMES`, theme, tagline and clock visible.
- `poweroff` on the guest: QEMU exited with code 0 at 22:21:18 UTC.
- Host `sha256sum` of the release qcow2 after the check: unchanged
  (`bc28442548e0cbf2a043f7a1c34b576ffa7818853fe8d0ed17ead4c8442626c6`).
- Time from QEMU start to EmulationStation on screen: about 10 minutes under
  TCG.

Not part of this check: gameplay (done in the earlier VM session). BIOS and
UEFI firmware boots were checked separately afterwards (sections 2.9 and
2.10). Raw log excerpts: `evidence/vm-logs/release-qcow2-boot-check.txt`.

### 2.9 Release image BIOS boot check — PASSED

On 2026-12-24 the joined release qcow2 was booted through normal BIOS firmware
instead of `-kernel`/`-initrd`: QEMU 11.2.0 default SeaBIOS, `-machine q35`,
TCG (2 vCPU, 3 GB RAM), virtio-blk disk with `snapshot=on` (release file not
written), `virtio-vga-gl` + `egl-headless`. The disk booted from its own boot
sector and `/boot/syslinux.cfg` (SysLinux) to the Batocera kernel and initrd
(`/proc/cmdline`: `BOOT_IMAGE=/boot/linux label=BATOCERA ... initrd=/boot/initrd.gz`).
Script: `tools/vm-boot-qcow2-firmware.sh bios`.

- DMI: `SeaBIOS rel-1.17.0-0-gb52ca86e094d-prebuilt.qemu.org`,
  `Standard PC (Q35 + ICH9, 2009)`; no `/sys/firmware/efi` directory.
- Timeline (UTC): QEMU start ~23:02:30, SSH up ~23:12, `fs-boot start`
  23:13:07 (`F1 dispatcher mounted`, sync OK), `fs-boot done` 23:14:59,
  EmulationStation screen first seen 23:21:57; screenshot 09 captured 23:23
  UTC (guest clock 00:23).
- `funkstation selfcheck`: `OK`, 77 files (missing 0, modified 0), `neon-pulse`
  OK. EmulationStation running with `--resolution 1920 1080 --fullscreen-borderless`.
- Screenshot `evidence/screenshots/09-release-qcow2-bios-boot.png`: 1920x1080
  FunkStation FNF Engines screen with 7 adapters.
- Clean `poweroff`; QEMU exit code 0 at 23:25:30 UTC; host SHA-256 unchanged
  (`bc2844…26c6`).
- QEMU printed repeated `virtio_gpu_virgl_process_cmd: ctrl 0x103, error 0x1203`
  messages; no effect on the guest screen.
- Log: `evidence/vm-logs/release-qcow2-bios-boot-check.txt`.

### 2.10 Release image UEFI boot check — PASSED

UEFI boot of the same release qcow2 with OVMF: pflash unit 0 = Debian `ovmf`
2025.02 `OVMF_CODE_4M.fd` (3.65 MB, read-only), pflash unit 1 = a fresh copy of
`OVMF_VARS_4M.fd` (540,672 bytes, writable), `-machine q35`, TCG (2 vCPU, 3 GB
RAM), virtio-blk disk with `snapshot=on`, `virtio-vga-gl` + `egl-headless`.
Default OVMF variables (no Secure Boot). Serial log: OVMF `BdsDxe` selected
`UEFI Misc Device` (virtio disk), then GRUB printed `Booting Batocera.linux...`
and loaded the kernel. The OVMF debug log from an earlier probe run with
QEMU's bundled debug firmware shows the removable-path chain
`\EFI\BOOT\BOOTX64.EFI` → `fbx64.efi` → `\EFI\batocera\BOOTX64.CSV` →
`shimx64.efi` → `grubx64.efi`. Script:
`tools/vm-boot-qcow2-firmware.sh uefi`.

- Timeline (UTC): QEMU start ~23:43:50 (Dec 24), SSH up 23:48:46, `fs-boot
  start` 23:49:11 (`F1 dispatcher mounted`, sync OK), `fs-boot done` 23:50:05,
  EmulationStation screen captured 23:52:01; `poweroff` issued 23:59:46; QEMU
  exit code 0 at 00:01:38 (Dec 25).
- DMI: `Debian distribution of EDK II`, `2025.02-8+deb13u1`, `Standard PC
  (Q35 + ICH9, 2009)`; `/sys/firmware/efi/fw_platform_size` = 64.
- `funkstation selfcheck`: `OK`, 77 files (missing 0, modified 0), `neon-pulse`
  OK. EmulationStation running with `--resolution 1920 1080 --fullscreen-borderless`.
- Screenshot `evidence/screenshots/10-release-qcow2-uefi-boot.png`: 1920x1080
  FunkStation carousel with **FNF ENGINES** selected and `7 GAMES`.
- Local browser page refreshing the guest screenshot:
  `evidence/screenshots/11-os-in-browser.png` (guest clock 00:56, four minutes
  later than screenshot 10).
- Clean `poweroff`; QEMU exit code 0 at 00:01:38 UTC on 2026-12-25; host
  SHA-256 unchanged (`bc2844…26c6`).
- Logs: `evidence/vm-logs/release-qcow2-uefi-boot-check.txt`,
  `evidence/vm-logs/uefi-nongl-note.txt`.

Notes from the display and firmware checks:

- Non-GL UEFI run (`virtio-vga` on QEMU VNC): OVMF, shim, GRUB and the kernel
  booted, the boot hook completed (23:38:41–23:39:18 UTC) and VNC showed the
  Batocera splash then the FunkStation startup splash
  (`evidence/screenshots/12-uefi-boot-splash-nongl.png`), but labwc exited
  (`Could not initialize EGL`; `/var/log/labwc.log`) and EmulationStation did
  not start. QEMU VNC also cannot show the `virtio-vga-gl` output. The
  frontend needs a GL-capable QEMU display (`-display gtk,gl=on` or
  `egl-headless`). This is not a firmware failure.
- OVMF pair: QEMU 11.2.0's Windows installer has no x86 vars template.
  `edk2-x86_64-code.fd` (DEBUG build, `edk2-stable202608-prebuilt.qemu.org`)
  stopped with `ASSERT VariableNonVolatile.c(228)` on an all-0xFF vars file and
  page-faulted after loading shim with the Debian vars template; the matched
  Debian OVMF 4 MB code and vars pair worked.
- OS in browser: `evidence/screenshots/11-os-in-browser.png` is a local browser
  page that requested a fresh guest `grim` screenshot every second; frames
  arrived every few seconds under TCG during the UEFI run (QEMU VNC cannot
  show the GL screen).
- Logs: `evidence/vm-logs/release-qcow2-uefi-boot-check.txt`,
  `evidence/vm-logs/uefi-nongl-note.txt`.

## 3. Checks after the last code edits

After the final edits (theme settings merge, FunkEngine fullscreen and results
layout) these were run on the host:

- `python -m py_compile` on all edited modules: OK.
- `python -m unittest discover -s tests`: OK (35 tests, 1 skipped) — run before
  the results layout move; the FunkEngine tests were re-run after the layout
  change: 4 tests OK.
- `python tools/make_manifest.py`: 77 files.
- The VM received the final `funkengine/main.py` and `app-manifest.json` and
  `funkstation selfcheck` passed (section 2.6).
