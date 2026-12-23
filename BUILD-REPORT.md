# FunkStation — Build Report

**Date:** 2026-12-23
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

**Boot status of the release file:** the qcow2 was converted from the raw disk
that passed the VM test, and `qemu-img check` reports no errors. The release
qcow2 itself was **not booted again** after conversion. The test VM booted the
raw disk with QEMU `-kernel`/`-initrd`; a standard BIOS/UEFI boot was not
tested (`KNOWN-ISSUES.md` item 5).

## 3. Release assets

Uploaded to the GitHub pre-release `v0.1.0-alpha`:

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `funkstation-alpha-v0.1.0.qcow2.part-aa` | 1,887,436,800 | `d8330b592a1b114854b6aa1b66aee75874ecf3778ae350611b9ae63a08074795` |
| `funkstation-alpha-v0.1.0.qcow2.part-ab` | 1,887,436,800 | `c363127926ca000f43fabc6e18d0ba69d4aa9c12e30e8a962d5656c70b8f570d` |
| `funkstation-alpha-v0.1.0.qcow2.part-ac` | 745,537,536 | `8b28d1373b3daf22d1653ec9b29cf5bccb1b0e23f3f16c601b1928918787bf95` |
| `SOURCE-funkstation-v0.1.0-alpha.tar.gz` | 39,704,443 | `fc5577da55f6ac2939b5f5b4195c586c2dfc29e2118e1aa37f68e7ff11847323` |
| `SHA256SUMS` | 517 | (lists the joined qcow2, the 3 parts and the source archive) |

The source archive is `tar -czf` of `funkstation/` without `__pycache__`. The
repository excludes `funkstation/vendor/` (42 MB pygame-ce wheel and extracted
site-packages); the source archive includes it because it matches the
installed app folder.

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
- Reboot: settings, save and library persisted; `funkstation selfcheck` OK.
- Audio: QEMU HDA capture non-silent in 45 of 57 windows, peak 0.964, gameplay
  RMS 0.10–0.19 (`evidence/audio-capture-summary.txt`).

## 5. Published repository and release

- Repository `Flareon0703/FunkStation`, public, created and pushed with the
  GitHub CLI (`gh`) as account `Flareon0703`.
- Tag `v0.1.0-alpha`, pre-release `v0.1.0-alpha` with the five assets above and
  the release notes from `docs/RELEASE-NOTES-v0.1.0-alpha.md`.
- Source-only repository: no disk image, no vendor runtime and no
  owner-supplied reference GIF (`docs/reference/boot-sequence/*.gif`, rights
  unclear, kept out of the public repository and out of the image).
- See section 6 for the upload log.

## 6. Release upload log

<!-- UPLOAD-LOG -->

## 7. Known gaps at release time

See `KNOWN-ISSUES.md` (20 items) and `TEST-REPORT.md`. Main points: no physical
hardware test, no external engine verification, external engines need
user-supplied archives, live GameBanana and menu music daemon untested, boot
splash not verified, Desktop Mode installer not run end to end in the Alpha VM,
baseline x86-64 and Pi 3 not supported yet, release qcow2 not re-booted after
conversion, results layout fix checked only with a host render
(`07-results-layout-host-render.png`).
