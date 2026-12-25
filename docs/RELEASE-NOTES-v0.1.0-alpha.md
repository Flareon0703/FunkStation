# FunkStation v0.1.0-alpha — release notes

**Release date:** 2026-12-24 (image built and assets uploaded 2026-12-23)
**Type:** pre-release (alpha), public
**Cost:** £0.00

FunkStation is a bootable Batocera 44-based gaming system for Friday Night
Funkin' mods: a six-entry Gaming Mode carousel, the original FunkEngine rhythm
engine with the original demo mod Neon Pulse, a mod library, engine adapters,
data-only themes, a GameBanana browser and an optional KDE Plasma Desktop Mode.

## What to download

| Asset | Size | Notes |
| --- | --- | --- |
| `funkstation-alpha-v0.1.0.qcow2.part-aa`, `.part-ab`, `.part-ac` | 3 parts (1800 MiB, 1800 MiB, 711 MiB) | Compressed qcow2 disk image, 18.5 GiB virtual disk (Batocera 44 x86-64-v3 + FunkStation overlay). Join with `cat funkstation-alpha-v0.1.0.qcow2.part-* > funkstation-alpha-v0.1.0.qcow2`. |
| `SHA256SUMS` | small | SHA-256 checksums of the joined qcow2, of each part and of the source archive. |
| `SOURCE-funkstation-v0.1.0-alpha.tar.gz` | 38 MiB | Copy of the `funkstation/` application folder with the bundled pygame-ce runtime (also includes the wheel and pygame's tests/docs; the image copy leaves those out). |

The source code is in this repository (tag `v0.1.0-alpha`).

## Verified in the test VM

- Boot to EmulationStation with the FunkStation theme and systems.
- FNF Engines list with seven adapters and rich metadata.
- **FunkEngine 0.1.0 → Neon Pulse**: song select, fullscreen gameplay,
  results, best score saved, exit 0, return to EmulationStation.
- Mod record marked `launched`, play count and Recently Played updated.
- `funkstation selfcheck`: 77 app files match the manifest, demo mod intact.
- Virtual sound card capture was non-silent, including during gameplay.
- The joined release qcow2 (same SHA-256 as the uploaded parts) was booted in QEMU (snapshot mode, `-kernel`/`-initrd`): boot hook ran, EmulationStation showed the FunkStation carousel, `funkstation selfcheck` passed, clean poweroff, checksum unchanged.
- On 2026-12-24 the same release qcow2 also passed normal BIOS (SeaBIOS) and UEFI (OVMF 2025.02, 4 MB pflash code + `OVMF_VARS_4M.fd` template) boots in QEMU without `-kernel`/`-initrd`: EmulationStation showed the FunkStation theme, `funkstation selfcheck` passed, clean poweroff, checksum unchanged. The QEMU command needs a GL-capable display (`virtio-vga-gl` with `-display gtk,gl=on` or `-display egl-headless`). Details: `BUILD-REPORT.md` section 2 and `evidence/`.
- Screenshots, logs, saved score and audio summary are in `evidence/`.

## Not verified (read before you install)

- Physical hardware; controllers; real audio devices.
- External engines (Psych Engine, Psych Engine EK, Kade Engine, Leather Engine,
  Codename Engine are **adapter only – not verified**; V-Slice is research
  only). No engine binaries are bundled.
- Live GameBanana requests; menu music daemon (mpv); boot splash video
  playback; Desktop Mode installation and switching in this VM; baseline
  x86-64; ARM64 / Raspberry Pi 3.
- Physical motherboards and firmware, Secure Boot on real hardware, and UEFI
  builds other than OVMF 2025.02 (BIOS and UEFI boot were tested only in QEMU,
  with SeaBIOS and OVMF).

## Known issues in this alpha

See `KNOWN-ISSUES.md` in the repository (20 items). Highlights:

- EmulationStation sorts the six systems alphabetically (FNF Engines, FNF Mods,
  Collections, Favourites, Recently Played, Other Games).
- Long engine descriptions clip slightly at the bottom of the description
  panel.
- The results screen layout fix after the VM run was checked only with a host
  render; VM screenshot 06 shows the earlier layout.
- First boot under QEMU TCG is slow (about 13 minutes in the test VM).

## Install in short

1. Join the parts and check `SHA256SUMS`.
2. Boot the qcow2 in QEMU (see `INSTALLATION.md`), or convert it to raw and
   write it to a spare 20 GB disk (not tested on hardware).
3. In EmulationStation: **FNF Engines → FunkEngine 0.1.0 → Neon Pulse → Enter**.
   Play with **D F J K** or the arrow keys; **Esc** to stop/exit.

## Licence

FunkStation's original code, art, music and the Neon Pulse mod are MIT
licensed. The Batocera base system and bundled third-party components keep
their own licences (`ACKNOWLEDGEMENTS.md`). No copyrighted Friday Night Funkin'
assets, music, charts or engine binaries are included.
