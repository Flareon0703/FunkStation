# Known Issues — FunkStation 0.1.0-alpha

Issues are grouped by area. "VM" means the QEMU x86-64-v3 test VM.

## High

1. **Not tested on physical hardware.** Only one QEMU VM was tested (TCG CPU,
   virtual GPU, virtual sound card). Real GPU drivers, HDMI audio, controllers
   and TVs are untested.
2. **Baseline x86-64, ARM64 and Raspberry Pi 3 are not supported yet.** The
   image uses Batocera 44 x86-64-v3. Pi 3 is on the roadmap
   (`docs/ROADMAP.md`).
3. **External FNF engines cannot be launched yet without user archives, and are
   unverified.** Psych Engine, Psych Engine EK, Kade Engine, Leather Engine and
   Codename Engine are data-only adapters ("adapter only – not verified").
   V-Slice is "research only". No engine binaries are bundled.
4. **Desktop Mode is not installed in the alpha image.** The KDE Plasma rootfs
   installer (`funkstation desktop install`) was not run end to end in the
   Alpha VM. The earlier proof of concept passed (`poc/kde-labwc/RESULT.md`).
5. **Release image firmware boot: tested in QEMU only.** BIOS (SeaBIOS) and
   UEFI (OVMF 2025.02, 4 MB pflash code + `OVMF_VARS_4M.fd` template) boots of
   the release qcow2 reached EmulationStation with the FunkStation theme and passed
   `funkstation selfcheck` on 2026-12-24 (`BUILD-REPORT.md` section 2).
   Physical motherboards, other firmware implementations, Secure Boot on real
   hardware and UEFI boot with other OVMF builds were not tested. Under TCG
   the boot is slow (8–20 minutes to EmulationStation). QEMU needs a
   GL-capable display backend: non-GL `virtio-vga` shows the boot splash, then
   labwc exits because there is no EGL renderer.

## Medium

6. **FNF Mods list screen not re-checked in the final VM run.** The gaming-mode
   screenshots in `evidence/screenshots/` show the FNF Engines list. The FNF
   Mods gamelist/token are verified on disk and in unit tests, and Neon Pulse
   appeared in an EmulationStation list in the earlier grouped run.
7. **Carousel order is alphabetical in EmulationStation.** The generated
   `es_systems_custom.cfg` lists FNF Mods, FNF Engines, Recently Played,
   Favourites, Collections, Other Games. EmulationStation displays them as
   FNF Engines, FNF Mods, Collections, Favourites, Recently Played, Other
   Games. Changing the display order would need an EmulationStation setting.
8. **GameBanana live requests not tested.** `funkstation gamebanana browse`,
   `search` and `download` work against a fake transport in tests. Live API
   shape, rate limits and download speed were not checked against the real
   service.
9. **Menu music daemon not verified in the VM.** `funkstation music start`
   (mpv over a UNIX socket) and suspend/resume on game launch are implemented
   and unit-tested only for the library side.
10. **Boot splash video not fully verified.** Batocera's boot splash and the
    FunkStation startup splash ("POWERED BY FUNKSTATION") appeared during the
    non-GL UEFI probe (`evidence/screenshots/12-uefi-boot-splash-nongl.png`),
    but `splash.mp4` (7 s H.264) playback, timing and `boot-logo.png` were not
    verified.
11. **Controllers not tested.** Keyboard only (D/F/J/K or arrow keys, Enter,
    Esc). Gamepad mapping for EmulationStation comes from Batocera; FunkEngine
    itself listens to keyboard events only.
12. **FNF Engines entries other than FunkEngine do nothing when selected.**
    They have no demo mod; selecting one logs "no demo mod" and returns. This
    is by design but the UI gives no on-screen message.
13. **No in-place OS update flow yet.** Backups, restore, recover, self-check
    and diagnostics exist; applying an update to Batocera/FunkStation is not
    implemented.

## Low / cosmetic

14. **Long engine descriptions clip slightly** at the bottom of the
    description panel in EmulationStation (the known-limitations lines of the
    engine entries are cut off; the full text is in the gamelist and CLI).
15. **Results screen layout fix is not shown in a VM screenshot.** The overlap
    fix was checked with a host render (SDL dummy video driver,
    `evidence/screenshots/07-results-layout-host-render.png`); screenshot 06
    from the VM shows the older layout.
16. **FNF Engines cover art** uses the engine icon for FunkEngine; other
    adapters use the default cover.
17. **Audio evidence is from the virtual HDA capture only.** No physical or
    HDMI audio test.
18. **First boot under QEMU TCG is slow** (8–20 minutes to EmulationStation in
    the Alpha runs; `fs-boot.sh` alone took about 1–5 minutes). KVM is expected
    to be much faster but was not measured on this laptop.
19. **`test_copy_tree_safe_rejects_symlink` is skipped on Windows** without
    Administrator rights; it runs on Linux.
20. **Only one theme is rendered at a time.** Changing the theme needs
    `funkstation themes apply <id>` and an EmulationStation restart; there is no
    in-frontend theme menu yet.
