# FunkStation — Project Status

**Date:** 2026-12-24
**Version:** 0.1.0-alpha
**Money spent:** £0.00

## Status by area

| Area | Priority | Status | Notes |
| --- | --- | --- | --- |
| Build system (scripts, assets, manifest) | CRITICAL | PASSED | `tools/build_assets.py`, `tools/write_adapters.py`, `tools/make_manifest.py`, `tools/vm-deploy.sh`. No full Buildroot rebuild: Batocera 44 base + overlay. |
| Bootable OS | CRITICAL | PASSED (VM) | Batocera 44 x86-64-v3 image boots in QEMU (TCG), boot hook runs, clean poweroff, image produced. The joined release qcow2 (same SHA-256 as the uploaded parts) was booted in QEMU (snapshot mode) to the FunkStation screen with `-kernel`/`-initrd` and through normal BIOS (SeaBIOS) and UEFI (OVMF) firmware; selfcheck OK; checksum unchanged. Not tested on physical hardware. |
| Gaming Mode frontend | CRITICAL | PASSED (VM) | Six systems in `es_systems_custom.cfg`; carousel, FNF Engines list and theme render in EmulationStation (screenshots in `evidence/screenshots/`). ES displays systems alphabetically. |
| Persistent storage | CRITICAL | PASSED (VM) | Data in `/userdata/funkstation` (ext4 on the image); theme, systems, mod and library persisted across reboot (14:50 UTC); best score saved after the reboot and present in the image; self-check OK after reboot. |
| Real FNF engine (FunkEngine) | CRITICAL | PASSED (VM) | Song select, gameplay, results, best-score save, exit 0, launched from EmulationStation. |
| Mod launching from frontend | CRITICAL | PASSED (VM) | `fnfengines/funkengine.funkengine` → `funkstation es-engine` → `launch_mod("neon-pulse")`. External engine launch: NOT TESTED (no binaries bundled). |
| Mod manager | HIGH | PASSED (tests + VM seed) | Import, edit, versions, verify, repair, uninstall, favourites, collections. Unit tests pass. |
| Engine manager | HIGH | TESTING | 7 adapters, install/uninstall archive logic unit-tested. Only FunkEngine installed/launched in VM; other engines adapter only – not verified. |
| Desktop Mode | HIGH | PARTIAL | KDE Plasma + labwc proof of concept PASSED in an earlier VM (`poc/kde-labwc/RESULT.md`). Alpha image has installer, launcher and F1 dispatcher; `funkstation desktop install` is NOT tested end to end and the KDE rootfs is not in the image. |
| Mode switch | HIGH | PARTIAL | F1 dispatcher mount verified in VM boot log (`F1 dispatcher mounted`). Switching to Desktop Mode not exercised in the Alpha VM. |
| Controller | HIGH | NOT STARTED | Keyboard input only in the VM (QEMU sendkey). No gamepad test. |
| Audio | HIGH | TESTING | Virtual HDA capture non-silent, including gameplay. Real hardware audio, menu music daemon (mpv) not verified. |
| GameBanana | MEDIUM | TESTING | Client logic tested with a fake transport; live network browse/search/download NOT TESTED. |
| Themes | MEDIUM | PASSED (VM + tests) | 3 built-in themes, apply + ES render verified in VM; user theme import unit-tested. |
| Startup animation | MEDIUM | PARTIAL | `splash.mp4` (7 s, H.264) and `boot-logo.png` copied to `/userdata/splash`. Batocera and FunkStation startup splash screens appeared in a non-GL UEFI probe (`12-uefi-boot-splash-nongl.png`); `splash.mp4` playback and timing NOT verified. |
| Other Games | MEDIUM | PARTIAL | Batocera `ports` system renamed Other Games; present in carousel with 0 games. Desktop Mode port appears only when KDE rootfs is installed. |
| Updates / recovery | MEDIUM | PARTIAL | `backup`, `restore`, `recover`, `selfcheck` implemented and tested. In-place OS update flow NOT STARTED. |
| Other engines (Psych, Kade, Leather, Codename, V-Slice) | LOWER | BLOCKED | Adapter only – not verified. Need user-supplied official archives and testing. V-Slice: research only. |
| ARM64 / Raspberry Pi 3 | LOWER | NOT STARTED | Roadmap only. No hardware. |
| Polish | LOWER | PARTIAL | Long engine descriptions clip slightly in ES; results layout fixed after the VM run (host render check only). |

## Owner conditions (from the preflight)

1. **PoC scope respected** — the KDE PoC stayed minimal; the alpha adds scripts only.
2. **Baseline x86-64 preserved** — the alpha uses the x86-64-v3 Batocera 44 image only. Baseline x86-64 is NOT tested yet.
3. **Free/already-available build environments, £0 spent** — all work on the owner's laptop with free tools. `COST-REPORT.md`.
4. **Raspberry Pi 3 on the roadmap** — `docs/ROADMAP.md`. No performance claim.
5. **No copyrighted FNF assets or music** — only original FunkStation assets and free third-party software (`ACKNOWLEDGEMENTS.md`).
6. **Public GitHub repository** — owner confirmed account `Flareon0703` and creation; see the release section of `BUILD-REPORT.md`.

## Evidence

- `evidence/screenshots/` — 12 PNGs (carousel, FNF Engines list, after launch, song select, gameplay, VM results, results layout host render, release qcow2 boot, release qcow2 BIOS boot, release qcow2 UEFI boot, OS shown in browser, UEFI boot splash in non-GL probe).
- `evidence/vm-logs/` — boot.log, launch.log, funkstation.log, library snapshot, music logs, release qcow2 boot checks (kernel, BIOS and UEFI firmware).
- `evidence/saves/neon-pulse-neon-pulse.json` — best score saved by FunkEngine in the VM.
- `evidence/audio-capture-summary.txt` — QEMU HDA capture analysis.
- `TEST-REPORT.md` — commands run and results.
- `BUILD-REPORT.md` — image build, checksums, release steps.
