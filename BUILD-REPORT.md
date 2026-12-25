# FunkStation — Build Report

**Built:** 2026-12-23
**Published:** 2026-12-24
**Version:** 0.1.0-alpha
**Cost:** £0.00 (see `COST-REPORT.md`)
**Repository:** <https://github.com/Flareon0703/FunkStation>
**Release:** <https://github.com/Flareon0703/FunkStation/releases/tag/v0.1.0-alpha>

## 1. What was built

| Item | Result |
| --- | --- |
| Application | `funkstation/` overlay: CLI, mod library, engine adapters, themes, menu music library, GameBanana client, maintenance, Desktop Mode scripts, FunkEngine, original assets |
| Base | Official Batocera 44 x86-64-v3 disk image (19,865,292,800 bytes raw), used as-is |
| Deploy | `tools/vm-deploy.sh` copied `funkstation/` to `/userdata/funkstation` in the test VM, installed the desktop scripts, default music track, splash files, `/userdata/system/custom.sh` and ran `funkstation first-run` |
| VM test | QEMU 11.2.0 (TCG, 2 vCPU, 3 GB RAM, `virtio-vga-gl` + `egl-headless`, virtio HDA audio) on the Windows 11 host; FunkEngine demo played and exited cleanly; VM powered off cleanly at 15:27 UTC |
| App manifest | `funkstation/app-manifest.json`: 77 files, SHA-256 prefix `7f3ca78c3167dcc8`; `funkstation selfcheck` on the VM: `OK, 77 files (missing 0, modified 0)` |
| Unit tests | 35 tests, OK (1 skipped on Windows) — `TEST-REPORT.md` |
| Image | Compressed qcow2 from the cleanly powered-off raw disk; `qemu-img check`: no errors |
| Release image check | Release qcow2 parts joined and booted in QEMU (snapshot mode): boot hook OK, `selfcheck` OK (77 files), EmulationStation running, clean `poweroff`, image SHA-256 unchanged (`evidence/vm-logs/release-qcow2-boot-check.txt`). Firmware boot check (2026-12-24): BIOS (SeaBIOS) and UEFI (OVMF) boot of the release qcow2 passed (section 2) |
| Code commit | `746bef1` (release notes, docs, CI and this report are in the commits after it up to tag `v0.1.0-alpha`) |

Reproduce with `BUILDING.md` sections 1–4.

## 2. Image

```
qemu-img convert -c -O qcow2 batocera-zen3.img funkstation-alpha-v0.1.0.qcow2
```

| Property | Value |
| --- | --- |
| Format | qcow2, compat 1.1, zlib compression, 64 KiB clusters |
| Virtual size | 19,865,292,800 bytes (18.5 GiB); same size as the tested raw disk |
| Compressed file size | 4,520,411,136 bytes (4.21 GiB) |
| `qemu-img check` | No errors; 23.45 % allocated, 40.31 % fragmented, 31.36 % compressed clusters |
| Joined file SHA-256 | `bc28442548e0cbf2a043f7a1c34b576ffa7818853fe8d0ed17ead4c8442626c6` |

**Integrity check of the joined image:** the three parts were split from this
file, and the SHA-256 of the concatenated parts is the same value
`bc2844…26c6`. `sha256sum -c SHA256SUMS` on the parts reports `OK` for all
three.

**Boot status of the release file:** PASSED. The three release parts were
joined on 2026-12-23; the joined file hash matched `bc2844…26c6`. The release
qcow2 was booted in QEMU with the same `-kernel`/`-initrd` method as the test
VM, in snapshot mode (no write to the image file). The boot hook ran
(`fs-boot start`, `F1 dispatcher mounted`, sync OK, `fs-boot done`),
`funkstation selfcheck` reported `OK, 77 files (missing 0, modified 0)`, the
`neon-pulse` mod was OK, and EmulationStation showed the FunkStation carousel
with 7 games (`evidence/screenshots/08-release-qcow2-boot.png`). The VM powered
off cleanly; QEMU exit code 0; the host SHA-256 of the qcow2 was unchanged after
the test. Log: `evidence/vm-logs/release-qcow2-boot-check.txt`. Script:
`tools/vm-boot-qcow2.sh`.

**Firmware boot of the release file (2026-12-24):** PASSED for BIOS and UEFI.
Both runs used the joined release qcow2, snapshot mode, QEMU 11.2.0 TCG (2 vCPU,
3 GB RAM), q35, virtio-blk and `virtio-vga-gl` + `egl-headless`; no
`-kernel`/`-initrd`. Script: `tools/vm-boot-qcow2-firmware.sh`.

- **BIOS (SeaBIOS):** the disk booted from its own boot sector and SysLinux
  config (`/boot/syslinux.cfg`) to the Batocera kernel and initrd. Guest DMI:
  `SeaBIOS rel-1.17.0-0-gb52ca86e094d-prebuilt.qemu.org`, no `/sys/firmware/efi`.
  Boot hook 23:13:07–23:14:59 UTC, EmulationStation screen first seen 23:21:57
  UTC, screenshot 23:23 UTC (guest clock 00:23; 1920x1080 FNF Engines screen,
  7 adapters, `evidence/screenshots/09-release-qcow2-bios-boot.png`), `funkstation
  selfcheck` OK (77 files, 0 missing/modified, neon-pulse OK), clean `poweroff`,
  QEMU exit code 0 at 23:25:30 UTC, host SHA-256 unchanged. Log:
  `evidence/vm-logs/release-qcow2-bios-boot-check.txt`.
- **UEFI (OVMF):** Debian `ovmf` 2025.02 4 MB pflash pair: `OVMF_CODE_4M.fd`
  (3.65 MB, read-only pflash) + a fresh copy of `OVMF_VARS_4M.fd` (540,672
  bytes, writable pflash), default OVMF variables (no Secure Boot). The
  passing run's serial log shows `BdsDxe` selecting `UEFI Misc Device` (the
  virtio disk), then GRUB `Booting Batocera.linux...`; the OVMF debug log from
  an earlier probe with QEMU's bundled debug firmware shows the removable-path
  fallback `\EFI\BOOT\BOOTX64.EFI` → `fbx64.efi` → `\EFI\batocera\BOOTX64.CSV`
  → `shimx64.efi` → `grubx64.efi`. Guest DMI:
  `Debian distribution of EDK II` `2025.02-8+deb13u1`; `/sys/firmware/efi`
  present (64-bit). Timeline (UTC): QEMU start ~23:43:50 (Dec 24), SSH up
  23:48:46, boot hook 23:49:11–23:50:05, EmulationStation screenshot 23:52:01
  (1920x1080 carousel, FNF ENGINES selected, `7 GAMES`,
  `evidence/screenshots/10-release-qcow2-uefi-boot.png`), clean `poweroff`,
  QEMU exit code 0 at 00:01:38 (Dec 25), host SHA-256 unchanged, `funkstation
  selfcheck` OK (77 files, 0 missing/modified, neon-pulse OK). Log:
  `evidence/vm-logs/release-qcow2-uefi-boot-check.txt`.
- **Display note:** with non-GL `virtio-vga` on QEMU VNC the UEFI firmware,
  kernel and boot hook ran and the Batocera and FunkStation boot splashes
  appeared (`evidence/screenshots/12-uefi-boot-splash-nongl.png`), but labwc
  exited (`Could not initialize EGL`) and EmulationStation did not start. QEMU VNC also cannot show the `virtio-vga-gl` output. The
  frontend needs a GL-capable QEMU display (`-display gtk,gl=on` or
  `egl-headless`); `evidence/screenshots/11-os-in-browser.png` is a local
  browser page that requested a fresh guest `grim` screenshot every second
  (frames arrived every few seconds under TCG) during the UEFI run.
- **OVMF note:** QEMU 11.2.0's Windows package contains
  `edk2-x86_64-code.fd` (a DEBUG build, `edk2-stable202608-prebuilt.qemu.org`)
  and no x86 vars template. With an all-0xFF vars file it stopped with
  `ASSERT VariableNonVolatile.c(228)`; with the Debian vars template it
  page-faulted after loading shim. The matched Debian OVMF 4 MB code and vars
  pair worked.

## 3. Release assets

Uploaded to the GitHub pre-release `v0.1.0-alpha`:

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `funkstation-alpha-v0.1.0.qcow2.part-aa` | 1,887,436,800 | `d8330b592a1b114854b6aa1b66aee75874ecf3778ae350611b9ae63a08074795` |
| `funkstation-alpha-v0.1.0.qcow2.part-ab` | 1,887,436,800 | `c363127926ca000f43fabc6e18d0ba69d4aa9c12e30e8a962d5656c70b8f570d` |
| `funkstation-alpha-v0.1.0.qcow2.part-ac` | 745,537,536 | `8b28d1373b3daf22d1653ec9b29cf5bccb1b0e23f3f16c601b1928918787bf95` |
| `SOURCE-funkstation-v0.1.0-alpha.tar.gz` | 39,704,443 | `fc5577da55f6ac2939b5f5b4195c586c2dfc29e2118e1aa37f68e7ff11847323` |
| `SHA256SUMS` | 517 | `516dfee54fc8091ac4d9cd558ff737de0463da7205fd48dbddd67507baad93e7` (lists the joined qcow2, the 3 parts and the source archive) |

The source archive is `tar -czf` of `funkstation/` without `__pycache__`.
The repository excludes `funkstation/vendor/` (42 MB pygame-ce wheel and
extracted site-packages). The source archive includes the full `vendor/`
folder (wheel, site-packages, and pygame's tests and docs); the copy in the
image has the same app code, but `tools/vm-deploy.sh` leaves out the wheel and
`pygame/tests` and `pygame/docs`.

How to join and check:

```
cat funkstation-alpha-v0.1.0.qcow2.part-aa \
    funkstation-alpha-v0.1.0.qcow2.part-ab \
    funkstation-alpha-v0.1.0.qcow2.part-ac > funkstation-alpha-v0.1.0.qcow2
sha256sum funkstation-alpha-v0.1.0.qcow2
# expected: bc28442548e0cbf2a043f7a1c34b576ffa7818853fe8d0ed17ead4c8442626c6
```

## 4. What the test VM proved

- Boot to EmulationStation with the FunkStation theme; boot hook
  `custom.sh` → `fs-boot.sh` ran (`F1 dispatcher mounted`, sync OK).
- Carousel with the six FunkStation systems (`01-gaming-mode-carousel.png`).
- FNF Engines list with 7 adapters (`02-fnf-engines-list.png`).
- Selecting FunkEngine launched
  `funkstation es-engine /userdata/roms/fnfengines/funkengine.funkengine` →
  `launch_mod("neon-pulse")` → song select (`04`), gameplay with 6 key presses
  and score 252 (`05`), results Rank D, NEW BEST 0.4 % (`06`, earlier results
  layout), Esc → exit 0 → EmulationStation returned (`03`).
- Library updated: `Compatibility: launched`, `Play count: 2`, Recent entry
  `neon-pulse.funkrecent`, gamelist written, best score saved at
  `/userdata/funkstation/saves/neon-pulse/scores/neon-pulse-neon-pulse.json`.
- Reboot (14:50 UTC): theme, systems, mod and library persisted;
  `funkstation selfcheck` OK. The best score was saved by the next run at
  15:20 UTC, after the reboot, and is in the image.
- Audio: QEMU HDA capture non-silent in 45 of 57 windows, peak 0.964, gameplay
  RMS 0.10–0.19 (`evidence/audio-capture-summary.txt`).

## 5. Published repository and release

- Repository `Flareon0703/FunkStation`, public, created and pushed with the
  GitHub CLI (`gh`) as account `Flareon0703`.
- Tag `v0.1.0-alpha`, pre-release `v0.1.0-alpha` with the five assets above and
  the release notes from `docs/RELEASE-NOTES-v0.1.0-alpha.md`.
- After publication, docs-only accuracy fixes were pushed to `main`; the tag
  `v0.1.0-alpha` stays at `bdfd738` (tested app code and assets unchanged).
  A second docs-only update on 2026-12-24 records the BIOS/UEFI firmware boot
  checks and the QEMU display requirement; the release notes text on GitHub
  was updated to match `docs/RELEASE-NOTES-v0.1.0-alpha.md`.
- Repository contents: source, docs, tests, tools, evidence and this report.
  The repository has no disk image (the image is split into release assets
  only), no vendor runtime (`funkstation/vendor/`, 42 MB) and no owner-supplied
  reference GIF (`docs/reference/boot-sequence/*.gif`, rights unclear, kept
  out of the public repository). The source archive asset includes the full
  `funkstation/vendor/` folder.
- See section 6 for the upload log.

## 6. Release upload log

All five assets were uploaded to the draft release with `gh release upload`
(2026-12-23, UTC); GitHub state for each asset is `uploaded`.

| Asset | Upload finished (UTC) | GitHub digest |
| --- | --- | --- |
| `SHA256SUMS` | 22:02:44 | `sha256:516dfee54fc8091ac4d9cd558ff737de0463da7205fd48dbddd67507baad93e7` (matches local file) |
| `SOURCE-funkstation-v0.1.0-alpha.tar.gz` | 22:02:58 | matches local SHA-256 |
| `funkstation-alpha-v0.1.0.qcow2.part-aa` | 22:10:48 | matches local SHA-256 |
| `funkstation-alpha-v0.1.0.qcow2.part-ab` | 22:18:36 | matches local SHA-256 |
| `funkstation-alpha-v0.1.0.qcow2.part-ac` | 22:21:37 | matches local SHA-256 |

The draft release was then published as pre-release `v0.1.0-alpha` (tag
`v0.1.0-alpha` on `main`) on 2026-12-24 at 10:50 UTC.

## 7. Known gaps at release time

See `KNOWN-ISSUES.md` (20 items) and `TEST-REPORT.md`. Main points: no physical
hardware test, no external engine verification, external engines need
user-supplied archives, live GameBanana and menu music daemon untested, boot
boot splash video playback not verified, Desktop Mode installer not run end to end in the Alpha VM,
baseline x86-64 and Pi 3 not supported yet, firmware boot of the release qcow2
verified only in QEMU (SeaBIOS and OVMF 2025.02, no physical hardware, no
Secure Boot), gameplay not repeated on the release qcow2 (the raw disk from
the same build was played), results layout fix checked only with a host render
(`07-results-layout-host-render.png`).
