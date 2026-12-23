# FunkStation — Stage 1 Technical Preflight

**Status:** Stage 1 approved with six conditions. The conditions and the revised Stage 2 plan are in `docs/preflight/STAGE-2-REVISION.md`; the KDE proof of concept is in `poc/kde-labwc/RESULT.md`. Revised Stage 2 plan awaits owner approval. No Stage 2 implementation has started, no public GitHub repository exists, and no paid resource has been used.

**Date:** 2026-12-23 (PoC status updated; Stage 1 content unchanged from 2026-12-22)

**Scope:** Technical preflight for a Batocera-derived gaming operating system focused on Friday Night Funkin' (FNF). This document covers all 14 items in section 17 of the master prompt, the findings, the proposed architecture, the risks, and the stage plan. It does not contain product code, a Git repository or a built FunkStation image. A small KDE proof of concept and its evidence exist under `poc/kde-labwc/`; see `STAGE-2-REVISION.md`.

**How to read status words in this document:**

- **Confirmed:** checked in pinned upstream source, an official release, or a measured file.
- **Planned:** our design decision. Not built and not tested.
- **Unverified:** evidence exists, but it has not been tested on FunkStation.
- **Unsupported:** no working method is known today.
- **Tested (PoC):** run in a local virtual machine for the KDE proof of concept only; see `poc/kde-labwc/RESULT.md`. This is not a full FunkStation image test.

---

## 1. Executive summary

FunkStation is technically feasible as an independent OS derived from Batocera Linux. The most realistic path is to base it on the **Batocera 44 "Malachite" release branch**, keep Batocera's Buildroot build system, boot chain, storage model, update scripts and EmulationStation fork, and add FunkStation as an external layer plus a custom EmulationStation fork.

The main findings are:

1. **Base OS is solid.** Batocera 44 already builds x86-64, x86-64-v3 and AArch64 images, including a 64-bit Raspberry Pi 3 image (`bcm2837`). It uses Buildroot, an immutable SquashFS system, a persistent `/userdata` partition, SysVinit, EmulationStation, and an mpv-based boot splash.
2. **The build and test lab is still limited, but a free local VM path was proven.** This Windows laptop has 8 GB RAM, 4 logical CPUs and about 8.4 GB free disk. Batocera's build documentation asks for 8 GB RAM minimum and roughly 80 GB (Raspberry Pi 3) to 165 GB (x86-64) of free disk per platform. Docker and a WSL distro are not installed. A portable QEMU 11.2 with TCG software emulation ran the official Batocera 44 x86-64-v3 image and the KDE PoC, but it cannot build full images. Free hosted options were investigated (GitHub Actions, Codespaces, Oracle Always Free); none is a complete x86-64 image builder. No paid cloud was used. See `STAGE-2-REVISION.md` section 3.
3. **KDE Plasma is the hardest requirement.** Native KDE Plasma in Buildroot is not practical: the pinned Buildroot has only a few KF5 libraries and no KF6, Plasma, KWin or logind, while Batocera uses SysVinit. A real, working method exists: run an Arch Linux userland in a private mount namespace and run real KWin/Plasma nested inside Batocera's labwc Wayland session. A community add-on already documents this for Batocera 44 on x86-64. A minimal proof of concept now shows real Plasma 6.8 launching nested in Batocera 44's labwc on x86-64-v3 in one QEMU VM (TCG): a real Konsole window accepted keyboard input as UID 1000, wrote to `/userdata`, and the screen returned to Gaming Mode without a reboot (4 switches). It is not the full desktop. See `poc/kde-labwc/RESULT.md`. FunkStation must still bundle the desktop offline, pin and sign it, add host bridges for display and services, and test it. This remains a high-effort, high-risk work package.
4. **FNF assets and music cannot be bundled.** Engine source code is mostly permissive (Apache-2.0 or GPL-3.0), but FNF art, audio and music are proprietary and "All Rights Reserved". Several engine release archives contain those assets. FunkStation must not put FNF assets, FNF music, or engine builds containing those assets into the image or release files. The target playlist can only be a user-imported preset. Engine and asset distribution needs a legal review and a clear user-supplied asset path.
5. **Engine support is x86-64 first; ARM64 is unverified.** Official Linux builds exist for Psych Engine, Psych Engine Extra Keys, Leather Engine, Codename Engine and V-Slice (official itch desktop build). Most do not declare their CPU architecture. No engine has a released, hardware-tested Linux ARM64 build. Codename Engine merged ARM64 Linux CI work after its latest release candidate. Raspberry Pi 3 support for FNF engines is a research item, not a promise.
6. **The supplied boot GIF is a storyboard, not a finished splash.** It is 553 x 309, 9 frames, 180 ms per frame (1.62 s total), 5.56 fps, 256 colours. It cannot be upscaled into a quality 1080p, 6-8 s boot animation. Stage 9 must recreate the art at high resolution and animate it. Its characters also need a rights check.
7. **The target split is deliberate; baseline x86-64 is preserved.**
   - **x86-64-v3** (`zen3` board in Batocera), Wayland/labwc: first alpha target with Gaming Mode and KDE Desktop Mode.
   - **x86-64 baseline** (older PCs, X11 in Batocera 44): important Gaming Mode target, built and tested alongside x86-64-v3 from Stage 2. Desktop Mode is not claimed for it in the first alpha; Stage 8 evaluates it separately.
   - **Raspberry Pi 3 (bcm2837, AArch64, 1 GB)**: first-alpha Gaming Mode target. Desktop Mode is not supported on it. FNF engines remain unverified until built and tested on physical hardware.
   - **Raspberry Pi 4 and 5**: Gaming Mode targets, added after the x86-64-v3 and Pi 3 alpha. ARM64 KDE is a later evaluation on 4 GB+ models.
   - **Stable-release goal:** every board claimed as supported (x86-64-v3, x86-64 baseline, Pi 3, Pi 4, Pi 5) must be built and tested, unless the owner approves a narrower documented support list.
8. **GitHub Releases cannot hold the x86-64 image as one file.** GitHub limits each release asset to under 2 GiB; Batocera's x86-64 44 image is 4.38 GB compressed. Release images must be split into verified parts (or hosted elsewhere) and published with SHA-256 checksums. Hosted GitHub Actions runners (4 vCPU, 16 GB RAM, 14 GB guaranteed SSD) cannot reliably build full Batocera images; an owner-provided Linux builder is needed for full builds. No paid cloud is proposed.

### Decisions requested from the owner

The six approval conditions are addressed in `docs/preflight/STAGE-2-REVISION.md`. The revised Stage 2 plan awaits approval. The owner is asked to:

1. **Approve the revised Stage 2 plan** in `STAGE-2-REVISION.md` section 7.
2. **Confirm the builder path:** existing Linux hardware, or approved free-tier accounts (no paid cloud).
3. **Confirm the GitHub account** (`Flareon0703` or another), repository visibility, permissions and licence before any remote repository is created.
4. **Confirm the asset policy** and how legally owned FNF test assets will be supplied outside the repository.
5. **State which physical hardware is available** for Raspberry Pi 3, controller and baseline x86-64 tests. Virtual machines cannot prove Raspberry Pi or controller compatibility.

---

## 2. Evidence base and pinned baseline

All checks were made on 2026-12-22. The upstream project moves quickly; every fact below is tied to this baseline.

| Item | Pinned value | Notes |
| --- | --- | --- |
| Batocera base | Release branch `44`, commit `a3638a92778e8c4a7d2e69fc329ca77e6c901e90` (2026-11-18) | "Batocera 44 - Malachite" in `batocera-Changelog.md`. `master` was inspected only for comparison. |
| Buildroot | Submodule commit `5054e58c3592fc8147335bd3f48a52cba5ebd9f4`; `BR2_VERSION := 2026.05-git` | Batocera's Buildroot fork; do not modify it unless required. |
| Batocera EmulationStation | Upstream commit `04b2a9e6cee66e1b89434b8a2cfa23d952875e53` (v44 package) | C++ frontend. `master` is at `847c1c5` (2026-12-21). |
| Batocera x86-64 kernel | Linux `7.2.8` | From `configs/batocera-x86_64.board` on branch 44. |
| Batocera Pi 3 target | `bcm2837`, `BR2_aarch64=y`, Cortex-A53 | Linux from Raspberry Pi commit `8946ad8...`; labwc Wayland; no XWayland in the board config. |
| Batocera Pi 4 / Pi 5 targets | `bcm2711` / `bcm2712`, AArch64 | Pi 4: Cortex-A72; Pi 5: Cortex-A76; both labwc + XWayland. |
| Batocera license | LGPL-3.0-or-later for Batocera code | Per-file exceptions exist. Batocera's project policy forbids commercial sale and bundling ROMs/BIOS. |
| Batocera 44 images (measured) | x86-64: 4,375,978,681 bytes (4.08 GiB)<br>RPi 3: 1,957,316,201 bytes (1.82 GiB)<br>RPi 4: 2,308,840,368 bytes (2.15 GiB)<br>RPi 5: 2,434,826,446 bytes (2.27 GiB) | Gzip sizes from `updates.batocera.org` HEAD responses. Names: `batocera-x86_64-44-20261116.img.gz`, `batocera-bcm2837-44-20261115.img.gz`, `batocera-bcm2711-44-20261116.img.gz`, `batocera-bcm2712-44-20261115.img.gz`. An x86-64-v3 (`zen3`) image also exists. |
| Build documentation | Batocera wiki: "Compile batocera.linux" | Minimum 8 GB RAM (12 GB+ for MAME); 80-250 GB free per platform. Published estimates: x86-64 about 165 GB, bcm2837 about 80 GB, bcm2711 about 103 GB, bcm2712 about 105 GB (v41 numbers). |

Sources: [Batocera 44 branch](https://github.com/batocera-linux/batocera.linux/tree/44), [Batocera changelog](https://github.com/batocera-linux/batocera.linux/blob/44/batocera-Changelog.md), [compile wiki](https://wiki.batocera.org/compile_batocera.linux), [Batocera 44 EmulationStation package](https://github.com/batocera-linux/batocera.linux/blob/44/package/batocera/emulationstation/batocera-emulationstation/batocera-emulationstation.mk), [license notice](https://github.com/batocera-linux/batocera.linux/blob/44/LICENSE-NOTICE), [Batocera license wiki](https://wiki.batocera.org/license).

### What was inspected

- Batocera 44 board files, package recipes, init scripts, update script, splash scripts, storage setup and license files.
- Batocera EmulationStation v44 source tree (`AudioManager`, system/collection views, theme documentation).
- Batocera's pinned Buildroot fork for KDE, Plasma, KWin and logind packages.
- Release pages and release assets for the six FNF engine projects.
- GameBanana API documentation, terms and FNF game record.
- Official Batocera and community documentation for the KDE chroot approach.
- The owner-supplied GIF: metadata, every frame, and a visual contact sheet.
- This computer's CPU, RAM, free disk, operating system and installed tooling.

---

## 3. How Batocera works today

These findings shape the fork. They come from the pinned Batocera 44 source unless noted.

### 3.1 Build system

- Batocera is a Buildroot **external tree**. Board files are in `configs/batocera-<board>.board`; `configs/createDefconfig.sh` expands include lines into a defconfig. Buildroot itself is the `buildroot/` submodule.
- The official build path is Docker. The build container is Ubuntu 26.04 (`docker/Dockerfile`). Make targets have the form `make <board>-build`, `make <board>-cleanbuild`, `make <board>-config`, `make <board>-pkg PKG=<name>`, and `DIRECT_BUILD=1` exists for native Ubuntu builds. Output appears under `output/images/batocera/images/<board>/`.
- Images are assembled with `genimage`. x86 targets use SysLinux, EFI, shim and GRUB; ARM targets use board-specific firmware/U-Boot layouts. The result is a raw disk image, not an ISO.
- Every image contains a complete userland. There is no runtime `apt`/`pacman`. Flatpak exists on x86-64 targets and is used for add-on apps, not for the base system.

**Implication for FunkStation:** add FunkStation files as external packages, board overlays and configs. Keep the Buildroot submodule unchanged where possible. Do not turn FunkStation into a desktop app or a container that sits beside Batocera.

### 3.2 Boot and root filesystem

- `/boot` is a FAT partition. The root filesystem is a read-only SquashFS image (`batocera`). `/userdata` is a separate persistent ext4 filesystem.
- On x86, SysLinux, GRUB and signed shim binaries are present in the boot chain. On Raspberry Pi, firmware files and `config.txt`/`cmdline.txt` live on the boot partition.
- Runtime changes to the read-only root are temporary unless saved with `batocera-save-overlay` into `/boot/boot/overlay`. This is not the normal user-data path.
- Splash services: `S03system-splash` draws an early logo on the framebuffer. `S28splash` runs `mpv` directly on DRM (`--vo=gpu-next,drm,sdl` or `--vo=gpu --gpu-context=drm`; x86 adds `--hwdec=vaapi,auto`; Raspberry Pi uses `--hwdec=drm-copy`). `S30splashscreencontrol` controls the hand-off. `S31emulationstation` starts the frontend. `splash.screen.enabled=0` in `/boot/batocera-boot.conf` disables the splash. Users can drop their own image or MP4 into `/userdata/splash`.

**Implication for FunkStation:** reuse the existing mpv DRM pipeline and init ordering for the FunkStation intro. Add skip handling, brand assets and a clean hand-off; do not add a second video stack. Keep the splash from blocking EmulationStation longer than necessary.

### 3.3 Persistent storage

- On boot, `S11share` mounts `/userdata` from internal storage (or another configured share device), using `/boot/batocera-boot.conf` (`sharedevice=INTERNAL` by default; `autoresize=true` enlarges the partition at first boot).
- `S12populateshare` and `batocera-userdatainit` seed default directories from `/usr/share/batocera/datainit`.
- Existing directories include `/userdata/system`, `saves`, `music`, `screenshots`, `roms`, `bios`, `themes`, `splash` and `downloads`-style locations. Batocera's share system can place some of these on an external disk or network share.
- `/tmp`, `/var`, `/run` and `/media` are tmpfs. `/media` is the mount root for removable storage.

**Implication for FunkStation:** use `/userdata/funkstation/` as the canonical location for all FunkStation data and keep Batocera's existing directories untouched. Do not switch `sharedevice` automatically. External disks are import/export sources by default. Moving the whole share to another disk must remain an explicit Batocera user setting, because it moves saves and ROMs too.

### 3.4 Frontend and session

- EmulationStation is C++ with SDL2, SDL2_mixer, FreeType, libVLC, libcurl, RapidJSON and OpenGL/GLES. Batocera generates system metadata (`batocera-es-system`). Themes are XML plus images, fonts and sounds.
- On Batocera 44, the baseline `x86_64` board uses X11 (`BR2_PACKAGE_SDL_X11=y`, no labwc). The separate `zen3` board (x86-64-v3) uses labwc/Wayland plus XWayland. Raspberry Pi 3/4/5 and most ARM boards use labwc. Pi 3 uses the GLES2 renderer.
- `S31emulationstation` starts the frontend as root with `HOME=/userdata/system`, inside a D-Bus session wrapper. `emulationstation-standalone` supervises it and already has a suspend/resume mechanism: write `/tmp/suspend.please`, stop ES; the supervisor waits on `/tmp/es-resume.fifo`; another program (today Kodi) can use the screen; then writing `resume` to the FIFO restarts ES. `S31emulationstation suspend` and `resume` wrap this.
- Batocera exports `DBUS_SESSION_BUS_ADDRESS=unix:path=/run/dbus/system_bus_socket` in `/etc/profile.d/dbus.sh`. `XDG_RUNTIME_DIR` is `/var/run` (via `xdg.sh`). There is no systemd-logind. These are desktop-unfriendly assumptions and must be isolated from a Plasma session.
- Existing audio: `es-core/src/AudioManager.{h,cpp}` uses SDL2_mixer, opens the audio device, plays per-system/theme playlists with `playRandomMusic()`, supports volume and stop/fade, and offers basic playlist selection. There is no full queue with repeat control, pause/resume, previous/next or custom playlists yet.

### 3.5 Update system

- `batocera-upgrade` downloads `boot.tar.xz` from `https://updates.batocera.org/<board>/<channel>/last/` (or a custom URL). It checks free space and board type, checks an **optional MD5**, extracts the tar into `/boot`, backs up a small set of config files, updates bootloaders/firmware where applicable, and writes new `batocera.update`/`rufomaculata.update` images that are renamed at the next boot.
- The script does not verify a signature. There is no A/B slot or rollback path in the script; it modifies `/boot` in place. `/userdata` is separate and is not erased by this process.

**Implication for FunkStation:** do not use Batocera's update server or unmodified Batocera updates for a rebranded OS. Build our own signed update flow on top of the existing boot layout. Add mandatory integrity checks, a boot-success marker, recovery and a rollback path where storage allows. Section 9 gives the design.

### 3.6 KDE gap

- Batocera 44 uses SysVinit and has no logind. Its Buildroot fork has a small KF5 set (four modules) and no KF6, Plasma, KWin, SDDM or elogind packages.
- Plasma 6.8 and later is Wayland-only. KWin's DRM backend expects a logind-style seat, but its nested Wayland backend does not own DRM and can run inside another compositor. Running the Plasma session as root is not supported.
- Therefore native KDE-in-Buildroot on SysVinit would mean packaging dozens of KDE repositories and adding a logind provider or switching init systems. That is a very large, high-risk rewrite. Section 8 compares the alternatives and recommends the bundled chroot approach.

---

## 4. Proposed FunkStation architecture

### 4.1 Component diagram

```text
Firmware / bootloader (SysLinux, GRUB+shim, Raspberry Pi firmware)
  -> Linux kernel
    -> SysVinit
       |- S03/S28 splash (mpv on DRM)  <-- FunkStation intro video + skip helper
       |- labwc (Wayland) or Xorg (baseline x86-64)
       |- EmulationStation fork (C++, runs as root as upstream does)
       |    |- FunkStation UI: carousel, library, engine manager, browser,
       |    |  setup wizard, music controls, settings
       |    |- Games / Other Games views (upstream ES systems)
       |    |- socket A: /run/funkstation/daemon.sock (unprivileged library API)
       |    |    -> funkstationd (Python 3, UID 1000)
       |    |         library DB, imports/validation, GameBanana client,
       |    |         engine catalog, playlists, update checks, staging
       |    `- socket B: /run/funkstation/helper.sock (root-only control API)
       |         -> funkstation-helper (small C root service)
       |              rebuilds launch plans from root-owned adapters;
       |              read-only mounts, UID drop, engine promotion,
       |              Desktop Mode, update apply, recovery
       `- /userdata (ext4, persistent)
```

### 4.2 Why this split

- **Keep EmulationStation in C++.** It already owns input, controller mapping, rendering, themes, system lists and the suspend/resume handshake. Forking it directly meets the "real gaming OS frontend" requirement and avoids an Electron or web shell on top of Batocera.
- **Put library logic in a separate unprivileged daemon (`funkstationd`).** Batocera already uses Python 3 widely. Python is suitable for SQLite, archive checks, HTTP, JSON schemas and job queues. The daemon runs as UID 1000 and can never modify the OS. ES shows state and sends commands over a local Unix socket.
- **Use two local sockets and one narrow root helper.** Untrusted content (mods, engine script code, desktop apps) must not run as root. ES runs as root, as upstream Batocera does, and is the only client of the root helper.
  - **Socket A: ES to `funkstationd` (unprivileged).** Library, import, metadata, GameBanana, playlists, update checks and staging. The daemon runs as UID 1000 and never performs privileged work.
  - **Socket B: ES to `funkstation-helper` (root-only).** The socket is mode 0600 and accepts peer UID 0. The helper re-validates every request and builds the launch plan itself from root-owned adapter manifests in `/usr/share/funkstation/adapters/` and root-owned engine files. Daemon-supplied data never provides an executable path or raw arguments. The daemon cannot call the helper.
  - The helper performs only fixed operations: launch or stop a game job in a private mount namespace as UID 1000; promote a validated staging tree into the root-owned engine store; enter or leave Desktop Mode; apply a verified OS update; manage boot/recovery flags.
- **Engines are root-owned read-only files.** Engine installs are first extracted and validated by the unprivileged daemon in a staging area. The helper then atomically moves the tree into `/userdata/funkstation/engines/` with root ownership and no write permission for UID 1000. A mod cannot modify its engine. Uninstalling a mod never has permission to delete an engine.
- **No shell strings from metadata are executed.** Launch arguments come from root-owned adapter manifests and are rebuilt by the helper, never from a mod's text fields or from daemon-supplied job data.

### 4.3 New components

| Component | Language | Runs as | Responsibility | Built from |
| --- | --- | --- | --- | --- |
| `funkstation-es` | C++ (ES fork) | root, like upstream | Carousel, FunkStation views, setup wizard, theme loading, music controls; client of socket A (daemon) and socket B (helper) | Batocera ES commit `04b2a9e` |
| `funkstationd` | Python 3 | UID 1000 `batocera` | Library DB, imports, archive safety checks, engine/mod metadata, GameBanana, update checks, playlists, download/import staging (no privileged execution) | New code |
| `funkstation-helper` | small C service | root | Root-only RPC from ES; rebuilds launch plans from root-owned adapters; namespace launch, UID drop, engine promotion, Desktop Mode, update apply, recovery | New code |
| `funkstation-adapters` | JSON manifests + schema + test tools | data (validated separately by daemon in Python and helper in C) | Engine detection signatures, fixed launch rules, save roots, limitations, provenance | New code and upstream research |
| `funkstation-desktop` | rootfs bundle + launch scripts | helper starts; Plasma runs as UID 1000 | Offline KDE Plasma Desktop Mode | Arch packages, pinned |
| `funkstation-update` | Python + shell hooks | daemon + helper | Signed manifests, download, verify, stage, boot commit, rollback | New code, reuses Batocera boot layout |
| `funkstation-theme` | XML, JSON, images, fonts, sounds | data only | Default theme, icons, backgrounds, palette, startup art | Original art only |
| `funkstation-setup` | ES C++ view | within ES | First-boot wizard | New code |
| `funkstation-splash` | H.264 videos + assets + skip helper | mpv/root helper | Startup, shutdown and restart videos | Recreated from the supplied reference |

### 4.4 Privilege and trust boundaries

| Boundary | Rule |
| --- | --- |
| OS image and `/boot` | Only signed FunkStation updates may change them. User data is never touched. |
| Engine store | Root-owned, read-only to the user; installed only from a validated staging tree. |
| Mod execution | UID 1000 in a mount namespace. Engine and mod payloads are mounted read-only. Writable directories are limited to the mod's own save/home tree. |
| Archive import | UID 1000 only. No archive is extracted as root. No install script is executed. No setuid bits. |
| Desktop Mode | Real Plasma and apps run as UID 1000 in a chroot. No root desktop session. No root terminal by default. |
| Frontend root process | Accepted upstream design for the first alpha. ES must not expose its local HTTP control API to the network. Privesc from ES to user apps is blocked by UID drop. Moving ES itself off root is a later hardening project. |
| Themes | Data only: XML, palette JSON, images, fonts, sounds, playlists. No scripts or executables. |

### 4.5 User-data layout

Canonical location: `/userdata/funkstation/`.

```text
/userdata/funkstation/
  engines/<engine-id>/<version>/          root-owned; manifest, payload support files, adapter id
  mods/<mod-uuid>/                        mod record; versions/<version-id>/ holds payload
  collections/                            exported collection definitions (JSON)
  artwork/<mod-uuid>/                     cached, imported and user-selected artwork
  themes/<theme-id>/                      user themes (data only)
  music/                                  user-provided audio files
  screenshots/                            FunkStation-visible screenshots
  saves/<mod-uuid>/home/                  default per-mod HOME/save tree (shared by versions)
  saves/<mod-uuid>/profiles/<id>/home/    optional save profiles (fresh saves, old engine branch)
  settings/                               library.db, config, job state, setup flag
  logs/                                   daemon, helper, launcher, update, desktop logs
  downloads/                              incoming archives and queued downloads
  desktop/rootfs/                         only if overlay fallback is used; see section 8
  desktop/home/                           Plasma home, Documents, browser profile
  desktop/state/overlays/<build-id>/      overlay upper/work, matched to the rootfs build ID
  backups/                                config/update backups (never automatic full wipes)
```

- `/userdata/system` stays Batocera's system area. Do not rename or move it.
- Existing `/userdata/music` and `/userdata/screenshots` stay valid. The music scanner can list both, with FunkStation's folder as the default for new imports. Existing files are never moved automatically.
- External storage is mounted under `/media` by Batocera. Import copies files into the canonical library. Running a mod directly from removable storage is not a first-alpha feature; it adds path and unmount risks.
- The SQLite database uses WAL mode and transactions. Every payload install/update/removal happens in a staging directory on the same filesystem and is committed by `rename()`. A journal entry makes interrupted operations recoverable at next start.
- A per-mod `mod.json` record is written next to the database row. Rebuilding `library.db` from these records is possible, which limits database-corruption damage.

---

## 5. Gaming Mode and the EmulationStation fork

### 5.1 Main navigation

A top-level FunkStation home view uses a horizontal carousel with six entries in this order:

1. **FNF Mods** — installed mod library and import action.
2. **FNF Engines** — engine manager.
3. **Recently Played** — ordered by last successful launch.
4. **Favourites** — mods and games marked as favourites.
5. **Collections** — user collections.
6. **Other Games** — Batocera systems, ports and future platforms.

Implementation plan:

- Base carousel behaviour, input mapping and controller hot-plug on ES's existing system view and carousel classes. Add a dedicated FunkStation UI mode instead of forcing mods into Batocera's `gamelist.xml` system model.
- FNF Mods, Engines, Recently Played, Favourites and Collections have separate views. "Other Games" hands off to existing ES system views so current Batocera emulator and port launching keeps working.
- Keyboard and controller navigation use ES input. Hotkeys keep their Batocera meaning outside text entry. Remote control support is inherited where Batocera supports CEC or LIRC; FunkStation does not promise support for every remote.
- Layouts use ES theme scaling and size classes. Test at 1280 x 720, 1920 x 1080 and 2560 x 1440, landscape; 4:3 support is best-effort with letterboxing unless later required.
- No function is shown as working until wired. Empty states link to real actions (Import mod, Add engine, Add music); no fake cards or dead buttons.

### 5.2 Mod card and action menu

The card and detail view show only known data, with an explicit "Unknown" state where data is missing: cover, name, description, creator, version, engine, engine version, last played, compatibility status. The detail/action menu contains Launch, Information, Settings, Favourite, Collection, Artwork, Versions, Installation path and Repair, plus Update check when a source is known and Uninstall.

### 5.3 Visual identity and theme system

- The default theme is original: purple, blue, pink and cyan palette; custom display font; original crown/equaliser/graffiti-inspired motifs; consistent icons; backgrounds sized for 16:9 and safe areas; animated transitions limited to lightweight transforms and fades that work on GLES2.
- Fonts must be original, open-licensed and recorded with their licence. Do not use a commercial font without permission.
- Theme layout: `theme.xml` plus data files and `palette.json`, `playlists.json`, `sounds/`, `backgrounds/`, `fonts/`. Theme XML support stays close to upstream ES, so existing theme knowledge still helps.
- Security: the loader reads a fixed set of file types. It rejects executables, scripts, symlinks that escape the theme directory, oversized files and external URL loads. Themes cannot define launch commands or scripts.
- Theme parts the user can customise: carousel layout options, colour palette, font files, background images, transition style, sound pack, startup artwork, playlists. Changing a theme never changes installed mods, engines or saves.
- Startup artwork and playlist files are copied into the theme folder and validated as data.

### 5.4 First-time setup wizard

A single ES wizard runs on first boot when `/userdata/funkstation/settings/setup.done` is absent. It has six short screens:

1. Language.
2. Display (output and mode; default from Batocera resolution).
3. Network (scan/join or Skip; fully optional).
4. Controller (press a button on a connected pad; Skip; change later in settings).
5. Storage (internal storage summary; optional import from USB; no formatting without a separate confirmation).
6. Startup intro preview and toggle, then Finish.

It writes through existing Batocera settings and a small `setup.json`. It must complete offline. A failed network step never blocks Finish.

---

## 6. Mod library and engine manager

### 6.1 Engine adapter manifest

Each engine integration has a validated JSON adapter under `package/funkstation` or the engine store. Required fields, matching the master prompt:

| Field | Example / rule |
| --- | --- |
| `engine_id`, `display_name` | Stable lowercase id; shown name. |
| `engine_version` | Exact version string. |
| `supported_os`, `supported_arch` | Explicit lists, e.g. `["linux"]`, `["x86_64"]`. |
| `support_status` | `native`, `tested-compat`, `unverified`, `unsupported`. |
| `dependencies` | Runtime libraries or helper packages. |
| `launch.executable` | Relative path inside the engine tree; validated, no arguments from arbitrary text. |
| `launch.args`, `launch.env` | Fixed argv array and environment overrides. |
| `mod_formats` | Accepted package shapes and folder names. |
| `detection_signatures` | Files and patterns with confidence weights. |
| `config_locations`, `save_locations` | Paths relative to the isolated HOME or engine tree. |
| `known_limitations` | Human-readable list. |
| `provenance` | Source URL, licence, artifact hash, date tested. |

An engine can have several adapter versions. The manager never treats a file extension alone as proof of compatibility. "Native" means an upstream build exists for that OS/CPU. "Tested compatibility" is used only after FunkStation tests pass on that exact engine version and platform. Importable files are not enough.

### 6.2 Engine compatibility findings

Checked 2026-12-22 against project releases. **None of these has been tested on FunkStation yet.**

| Engine | Latest release checked | Code licence | Published Linux build | Declared architecture | Stack | FunkStation status |
| --- | --- | --- | --- | --- | --- | --- |
| **Psych Engine** (`ShadowMario/FNF-PsychEngine`) | 1.0.4, 2025-03-24; repository archived 2025-03-31 | Apache-2.0 | `PsychEngine-Linux.zip`, plus Windows 32/64 and macOS | Linux archive is not labelled by CPU | Haxe, HaxeFlixel, OpenFL/Lime, hxcpp, LuaJIT, VLC | **Unverified.** First x86-64 engine test candidate. ARM64: no artifact. |
| **Psych Engine Extra Keys** (`FunkinExtraKeys/FNF-PsychEngine-EK`) | 0.4.6, 2024-08-11; archived | Apache-2.0 | `ek-linuxBuild-56acc57.zip`, plus Windows/macOS/mobile | Not labelled | Psych Engine 0.7.3 line; same native Haxe stack | **Unverified.** Low priority after Psych 1.0.4. Shares app/save namespace with Psych, so per-mod HOME isolation is required. ARM64: no artifact. |
| **Kade Engine** (`Kade-github/Kade-Engine`) | 1.8, 2021-10-24; archived | Apache-2.0 | Repo asset `Kade.Engine.1.8.7z` declares no OS; no verified official Linux binary | Not declared | Haxe 4.1.x, Lime/OpenFL, HaxeFlixel, hxcpp, LuaJIT, Polymod | **Unverified — source build required.** A Windows release could be tried through Wine as unverified compatibility (see below); Linux source build is preferred. Old toolchain makes it low priority. ARM64: unverified. |
| **Leather Engine** (`Leather128/LeatherEngine`) | Stable v0.4.2, 2022-06-14; v0.5.0 prerelease, 2026-04-04, source only; deprecated/archived | GPL-3.0-or-later | `Linux.Build.zip` at v0.4.2 | Not labelled | HaxeFlixel/OpenFL, Polymod, hxCodec, LuaJIT | **Unverified.** Deprecated upstream, low priority. GPL-3.0 copyleft review needed if redistributed. ARM64: no artifact. |
| **Codename Engine** (`CodenameCrew/CodenameEngine`) | v1.1.0-rc4, 2026-11-01 (prerelease) | Apache-2.0; NOTICE excludes assets and branding | `Codename.Engine-Linux.zip` | README lists Linux x64 and ARM64. rc4 has no ARM64 asset. Linux ARM64 support/CI was merged after rc4 (PR #1245, 2026-12-18) | Haxe 4.3.x, forked Lime/OpenFL/hxcpp/HaxeFlixel, HScript, libVLC | **x86-64 unverified; ARM64 unverified.** Main ARM64 experiment, but requires our own build and physical test. |
| **V-Slice / official Funkin'** (`FunkinCrew/Funkin`) | GitHub v0.8.7, 2026-08-23 (Android hotfix; source only). Official itch desktop 0.8.6 | Code Apache-2.0; assets All Rights Reserved | Official itch desktop files: Windows x64, macOS Universal, Linux x64 | Linux x64 only | Haxe/HaxeFlixel, native Lime/OpenFL/hxcpp, Polymod/HScript | **Unverified; asset restriction is the main blocker.** Do not redistribute desktop builds with bundled assets. ARM64: no official build. |

Notes:

- Engine release archives that include `assets/` from the base game contain FNF-owned art and music. They are not safe to redistribute. See section 9.6.
- Codename Engine files can contain FNF assets; its NOTICE says assets and branding are outside Apache-2.0.
- Linux save paths differ by engine. For example, source and project documentation place Psych's save under `~/.local/share/ShadowMario/PsychEngine/`, and Codename's under `~/.local/share/CodenameEngine/`. These paths must be confirmed against real archives before adapters ship. Per-mod HOME isolation prevents collisions between Psych and Extra Keys.
- First engine target: one x86-64 adapter that passes a real launch test (preferred: Psych Engine 1.0.4). First ARM64 experiment: Codename Engine built from its current source, tested on a Pi 4 or Pi 5 first, then Pi 3 if memory allows.

**Wine and compatibility-layer assessment (master prompt section 5):**

- **What Batocera provides.** Batocera 44 ships Wine on x86-64, including 32-bit/64-bit Windows game support and Wine bottles. Batocera's own documentation states that Wine is x86-only and works with x86/x86_64 builds. Batocera 44 stores Wine runner bottles under `/userdata/system/wine-bottles`. It is not a generic way to run x86 binaries on ARM.
- **When it helps.** A Windows-only engine archive could run under Wine on x86-64 when no usable native Linux build exists. The only plausible candidate in the current list is Kade Engine 1.8, if its `Kade.Engine.1.8.7z` asset proves to be a Windows build. Psych Engine, Extra Keys, Leather and Codename have native Linux archives; Wine adds no value for them. V-Slice has an official x86-64 Linux desktop build.
- **How it would be isolated.** A Wine adapter would create one dedicated `WINEPREFIX` inside the mod's selected save profile, run inside the same UID 1000 mount namespace, expose the engine/mod read-only, block host filesystem access where possible, and allow no network or winetricks installs during launch. It would never share Batocera's Windows game bottles or the user's `/userdata/system` profile.
- **Known risks.** Gamepad mapping, fullscreen/DRM hand-off, audio latency, OpenGL/Vulkan translation, video codec playback (the engine uses VLC), window focus, performance and Wine version drift can all break. A Wine wrapper must be treated as **unverified compatibility**, never as native support. It also does not remove any FNF asset or architecture restriction.
- **ARM64 and Pi 3.** Wine on AArch64 would need an x86-to-ARM translation layer such as Box64/FEX plus Wine. FunkStation does not plan to ship or support that path. Windows x86 engine builds are therefore not an ARM64 solution.
- **Decision.** Wine is an optional later experiment for legacy Windows-only engines on x86-64, after a native engine path works. It is not part of the first alpha acceptance gate. If tested, record the exact Wine runner, prefix template, engine version and pass/fail results per platform; keep the status "unverified compatibility" until a full launch, input, audio and save test passes.

### 6.3 Mod import and detection pipeline

1. **Select source:** ZIP, supported 7z archive (if `7zz` is available), unpacked folder, external storage, or a GameBanana download. RAR is supported only if a legally redistributable extractor is available; otherwise show a clear unsupported-format message.
2. **Validate archive before full extraction:** reject absolute paths, `..` traversal, symlinks, hard links, device/FIFO entries and duplicate-normalised paths. Enforce limits: file count, total uncompressed size, single-file size, compression ratio, path length. Reject encrypted archives for now.
3. **Extract into an isolated staging directory** as UID 1000. Strip executable bits from imported files. Never run a script from the archive.
4. **Identify engine and version** from known manifests and layout signatures. Examples: Polymod metadata for Kade-style mods, `data/config/modpack.ini` for Codename, engine-specific project/mod metadata for Psych-family packs. Keep the evidence list.
5. **Report uncertainty.** If no signature is clear, show "Engine could not be identified" with the files that hinted at each engine and let the user choose an installed adapter or cancel. Never silently guess.
6. **Check dependencies and collisions:** required engine/version, required base assets, files that overlap engine files, multiple top-level folders, duplicate mod IDs. Show a summary and ask for confirmation before install.
7. **Commit as a new version** under `mods/<uuid>/versions/<version-id>/` with SHA-256 per file, metadata and provenance. Keep the previous active version until the user switches or updates.
8. **Launch test:** only mark compatibility as "works" after a launch on that engine and platform. Until then the status is "imported / not yet verified".

### 6.4 Per-mod isolation and saves

- The helper starts each launch inside a private mount namespace (`unshare --mount`):
  - shared engine directory is bind-mounted **read-only** at the job's working root;
  - the selected mod version is bind-mounted **read-only** at the adapter's mod path (and only that mod);
  - writable instance directories are tmpfs or the mod's own save/home tree.
- `HOME`, `XDG_DATA_HOME`, `XDG_CONFIG_HOME` and `XDG_CACHE_HOME` point into the selected save profile's `home` directory. The default is `/userdata/funkstation/saves/<mod-uuid>/home`. That keeps config and saves separate per mod and avoids Psych/Extra Keys namespace clashes.
- The default save profile is shared by all versions of the same mod. Updating a mod keeps the same saves. A user can explicitly create a new profile (for example, fresh saves for an incompatible engine branch); the old profile is kept. There is no automatic migration and no automatic deletion.
- The process runs as UID 1000. It cannot write engine files. It cannot reach the root helper socket.
- If a mount-namespace launch is unavailable on a target kernel, the fallback is a staged read-only symlink tree plus the selected per-mod HOME. That fallback is weaker and must be labelled in tests.
- The helper resolves only the canonical mod ID and profile ID to a save path. A launch request cannot point HOME at an arbitrary directory.

### 6.5 Mod lifecycle

- **Install / multi-version:** keep several payload versions; one is active. Installing an update does not delete the old version.
- **Uninstall:** remove only the mod's registered payload, artwork cache and metadata after path checks. Keep saves and source archives by default. A separate "also delete saves" action requires explicit confirmation and names the exact folder.
- **Repair:** re-check payload hashes and permissions. Re-import from the cached archive or ask for the source archive if files are missing. Repair never edits a shared engine.
- **Edit metadata:** display title, description, creator, favourite, collection membership and cover art are stored in FunkStation metadata; mod payload files are not edited.
- **Artwork:** local image, image from the mod package, or cached GameBanana artwork. Resize and cache locally so covers work offline. Enforce image size limits and never execute SVG scripts; rasterise only trusted images or reject SVG.
- **Engine uninstall:** only from the engine manager. It lists dependent mods and asks for confirmation. Engines shared by installed mods are kept.
- **Collections:** definitions stored in the database and exportable to JSON under `collections/`. Built-in dynamic collections (Favourites, Recently Played) are queries, not copies.

### 6.6 GameBanana integration

**What is confirmed (checked 2026-12-22):**

- The Friday Night Funkin' GameBanana game ID is **8694**.
- The documented Core API exposes mod data through `Core/Item/Data` (name, description, screenshots, authors, file list, download URL, NSFW/withheld/trash flags, update fields) and listings through `Core/List/Section` (plus `Rss/New` feeds). Requests can return JSON.
- Mod downloads use GameBanana's `/dl/<fileId>` route, exposed in file records. This is the counted download path; FunkStation must not bypass it or re-host files.
- Apps are registered at `gamebanana.com/apps/add` by a GameBanana member. The only documented authentication call validates an app's API password/app ID/user ID.
- No numeric rate limit is published in the API docs. Community clients report aggressive throttling and HTTP 429. No full-text search endpoint is documented in the official API docs; community clients use an undocumented `apiv11` search route. The ToS gives GameBanana rights to hosted content, not to FunkStation; each mod's own licence still controls redistribution.

**Design:**

1. **Client location.** `funkstationd` owns all HTTP, caching and download jobs. ES only shows cached state and sends user actions. Network work never blocks the UI thread.
2. **App registration.** After approval, register a FunkStation app with a project-owned GameBanana account. Ask GameBanana to confirm (a) the supported search method, (b) any rate limit, and (c) whether a public open-source client should use app credentials. Never commit an API password, token or account password. If the documented API cannot provide search for a public client without a secret, use documented browse endpoints plus local filtering and discuss the search gap with the owner before using an undocumented route.
3. **Endpoints.** Use documented official endpoints first: `Core/List/Section` for game/category listings, `Core/Item/Data` for hydrated mod details, `Rss/New` for new-mod feeds, and file records for download URLs. Do not scrape HTML pages or hotlink images outside returned URLs. Descriptions arrive as HTML: sanitise to plain text and a small safe formatting subset; never render scripts or remote active content.
4. **Self-imposed rate policy.** Start conservative: one request at a time, at most about one request per second, bounded concurrency, no bulk crawling of the roughly 210,000 FNF submissions. On HTTP 429 or 5xx, stop and back off exponentially; show a calm "try later" state. Cache list pages for 6-24 hours, mod details for 12-24 hours, and local artwork for offline use. Manual refresh is explicit.
5. **Browsing.** Sections: search results (method per item 2), popular/trending/new listings, categories, and a mod detail page with cover, screenshots, creator links, description, licence, source link and file choices. Filter out withheld, trashed and obsolete entries. Hide NSFW entries by default; an adult setting may allow them only after an explicit opt-in. Never bypass age gates, login walls or download permissions.
6. **Download and import.** A download starts only when the user chooses a file. Show filename, size, upload date, creator and licence. Resolve the official `/dl/<fileId>` URL from the file record; follow only allowed redirects; store under `downloads/gamebanana/<mod-id>/`. Support HTTP Range resume and verify size and any available checksum before handing the file to the normal import pipeline. Users confirm the engine/install result like any local archive. Queue paused downloads and resume them when the user asks or when connectivity returns.
7. **Updates.** Save the GameBanana mod ID and chosen file ID in the mod record. "Check for updates" compares those against current file records, shows release notes/version/date, and installs the new file as another version. The old version remains until the user removes it. Unknown or manually imported mods have no automatic update source.
8. **Offline and failure behaviour.** The local library, installed mods, engines, saves, artwork cache and music work with no network. The browser shows cached pages and an offline notice for uncached actions. Downloads are queued, not lost. TLS errors, timeouts and API schema changes are logged and shown as errors; no silent retries in a tight loop. Never send telemetry or credentials in query strings that get logged.
9. **Attribution and licences.** Show the mod page link, creator profile link and the mod's licence/permission text where available. Downloads go straight from GameBanana to the user's machine. FunkStation does not mirror or bundle GameBanana mods.

**Blocking check for Stage 7:** if GameBanana cannot confirm any supported search path for a public client, the release can still offer documented browse + local filter, with the limitation stated. Using private/undocumented endpoints without confirmation is not part of this plan.

---

## 7. Audio and boot animations

### 7.1 Background music

Extend ES's existing `AudioManager` instead of adding a second player.

Plan:

- One music service for Gaming Mode. It lives for the whole ES run, so it keeps playing across category changes.
- Playlist sources: user playlists (`playlists.json` in settings or a theme), the `music/` folders, and optional per-collection lists. Import local audio through ES/daemon: copy into `music/`, read tags, reject unsupported formats with a clear message.
- Required controls: play/pause, previous/next, shuffle, repeat (off/all/one), volume, current track title/artist/album, queue view. Use a shuffled bag, not pure random, so tracks do not repeat too soon.
- Integration hooks:
  - ES announces launcher start over the daemon/helper path; music fades out and is freed/halted **before** the engine takes audio focus.
  - When the engine exits (normal exit or detected crash), ES receives the job result, returns to the same view, and resumes the saved queue position, paused state and track.
  - Entering Desktop Mode stops Gaming Mode music and releases the audio device. Returning resumes it.
  - Video previews may lower music volume using the existing `VideoLowersMusic` behaviour.
- No copyrighted tracks are included. The target list (Sporting, Boxing Match, Run, Bliss, Tsukareta B-Side / Manny Edition) is documented as a playlist preset that activates only when the user imports matching files with the correct rights. The shipped state is an empty music library with an import action, not broken placeholder rows.
- Instrumental versions are a user import choice. FunkStation will not download or bundle them.

### 7.2 Startup sequence

**What the current system does:** mpv plays `/usr/share/batocera/splash/splash.mp4` (or a user file in `/userdata/splash`) on DRM at `S28splash`. A short video ends and ES continues on the Wayland/X11 session started at `S31emulationstation`.

**FunkStation plan:**

- Replace the default splash asset with the FunkStation intro. Keep the upstream mpv DRM path and hardware decode flags. Pi 3 uses the 720p variant.
- Recreate the owner's reference as a 6.5 s sequence. See `docs/reference/boot-sequence/README.md` for the measured GIF facts and timeline.
- Required sequence: dark fade-in; logo reveal; neon lighting; equaliser; "POWERED BY FUNKSTATION"; "Starting FunkStation..."; loading indicator; smooth transition to Gaming Mode.
- Skip: Esc, Space, Enter, and controller Start/A close the splash quickly. A small input helper listens on evdev while the splash runs; mpv is controlled through its IPC socket. Skipping never leaves the screen stuck.
- Start ES in parallel. The splash never blocks ES initialization. Hand-off happens when the 6.5 s sequence finishes or on skip. Target: time to usable Gaming Mode is no more than `max(Batocera 44 baseline, 6.5 s) + 1.0 s` on the same hardware. If baseline boot is still running, the splash ends and the screen shows the normal frame until ES is ready. Measure this on every test target.
- Optional startup sound is a separate licensed audio track. Default volume follows the user's audio setting; a mute setting is respected.
- Poster frame: 1920 x 1080 PNG (and 720p variant) for early boot/logo and as the fallback if mpv fails. The splash service must time out safely and let ES start.
- Shutdown/restart: short 1.5-2 s fade/equaliser video from the same art set, run after ES exits and before poweroff/reboot, with a timeout so a failure cannot hang shutdown. Restart uses a variant or the same sequence with changing text. Sleep/wake hooks use Batocera's suspend/resume hooks if they work on the target.
- Do not animate while a game is launching. Do not play startup sound if the system is muted.
- Deliverables: clean layered source art at 1920 x 1080; two H.264 MP4s (1080p30 x86-64, 720p30 Pi 3), `faststart`, yuv420p; poster PNGs; skip helper; service scripts; measured boot logs.

### 7.3 Reference GIF facts

- 553 x 309, 9 frames, 180 ms per frame, 1.62 s, 5.56 fps, 256 colours, looping.
- It shows a composed composition becoming visible, not a finished 6-8 s timeline.
- It is preserved at `docs/reference/boot-sequence/neon-funkstation-boot-sequence.gif` with notes. It is not used directly at boot.
- The final artwork must be high-resolution, original or licensed, and may not copy the copyrighted FNF characters visible in the reference.

---

## 8. Desktop Mode with KDE Plasma

### 8.1 Requirement and constraint

The requirement is real KDE Plasma, lightweight where practical, sharing mods, engines, saves and user data with Gaming Mode, with a no-reboot switch where feasible, and offline use. KDE may not be silently replaced by XFCE, LXQt, Openbox or a web desktop.

Batocera 44 gives us:

- SysVinit, no logind, no PAM-based desktop session manager;
- ES running as root, with a root-owned `HOME` and a system-bus-as-session-bus workaround;
- Wayland/labwc on the x86-64-v3 image and ARM images, but X11 on the baseline x86-64 image;
- no KDE packages in its Buildroot tree.

### 8.2 Options considered

| Option | What it means | Cost | Risk | Verdict |
| --- | --- | --- | --- | --- |
| **A. Native Buildroot Plasma** | Add KF6, ~50 Plasma repositories, KWin, SDDM and logind/elogind to the Buildroot tree; change session plumbing | Very high: many packages plus an init/logind decision; permanent rebase burden | High: no prior Buildroot example; Batocera uses SysVinit; KWin expects a non-root logind-style session | **Reject for now.** Documented as a long-term option only. |
| **B. Bundled Arch rootfs + nested KWin in labwc** | Real Arch Linux + KDE packages in a chroot; KWin runs as a Wayland client in the host labwc; desktop apps run as UID 1000 | Medium-high: image build pipeline, session scripts, host bridges, offline bundle | Medium-high: package drift, GPU/audio/network/display bridge work; two userlands; bigger image | **Recommended.** Existing community implementation on Batocera 44 x86-64 proves the basic mechanism. |
| **C. Flatpak KDE apps** | Install KDE applications from Flathub | Low | Does not provide the Plasma shell or session | Not enough alone. May still be useful for optional apps later. |
| **D. Container/Webtop** | Remote-viewed Plasma in a container | Medium | Not local DRM, extra memory, not a true Desktop Mode | Reject. |

Evidence for option B: the Batocera Unofficial Add-Ons "KDE Plasma Desktop" page states that it installs an Arch Linux system in its own folder, runs it with chroot, starts KWin full screen inside Batocera's labwc, and logs out to EmulationStation. It lists x86_64 only, Batocera 44+ labwc, about 8 GB free on `/userdata`, and about 750 MB downloaded; Plasma takes 4-5 GB. Our design differs in important ways: the rootfs is bundled offline, signed and pinned; FunkStation owns the session and data paths; it is not a user-installed add-on.

KDE facts checked in source and release notes: Plasma 6.8+ is Wayland-only; KWin's session code supports logind/ConsoleKit/no-op sessions, not libseat; the nested Wayland backend avoids DRM ownership. Buildroot 2026.05 has only KF5's extra-cmake-modules, kcoreaddons, modemmanager-qt and networkmanager-qt; it has no KF6, Plasma, KWin, SDDM or elogind packages.

### 8.3 Proposed design (option B)

**Target for the first alpha Desktop Mode:** x86-64-v3 only, where labwc is already the Batocera compositor. Baseline x86-64 remains an important Gaming Mode target (section 10), but Desktop Mode is not claimed for it, Pi 3, Pi 4 or Pi 5 until each is built and tested.

**Proof-of-concept status (2026-12-23):** a minimal PoC in one local QEMU VM (TCG, no KVM) verified the mechanism: Plasma 6.8 nested in Batocera 44's labwc as UID 1000, keyboard input in a real Konsole window, a `/userdata` write as UID 1000, and 4 entries / 4 exits without a reboot (twice via F1 in EmulationStation). Not verified: audio (the VM has no sound device), pointer input, real-hardware performance. Not the full desktop. Details, timings and limits: `poc/kde-labwc/RESULT.md`; condition response: `STAGE-2-REVISION.md` section 1.

**Rootfs source and packaging:**

- Build an Arch Linux x86-64 rootfs at image-build time in a controlled container, from a pinned package snapshot. Install `plasma-meta`, the required KDE Frameworks/Qt packages, `dolphin`, `konsole`, `firefox` (or another reviewed browser), `ark`, `spectacle`, `plasma-nm`, `bluedevil`, `plasma-pa`, `kscreen`, `systemsettings`, `polkit` and `polkit-kde-agent`, NetworkManager, wpa_supplicant, BlueZ, UPower, udisks2, fonts, PipeWire/Pulse clients, Mesa drivers and XWayland. Do not install PIM/Akonadi, games, or an office suite.
- Remove caches, documentation and unneeded locales. Record the package list, versions and licences (SBOM). Keep Arch's package database for audit but do not expose a package manager to the user; OS updates replace the rootfs bundle.
- Remove Arch default users. Create the desktop user with UID/GID 1000 and group memberships that match `batocera` (input, audio, video, render where present). The chroot process drops to UID 1000 before Plasma starts.
- Bundle the rootfs inside the OS image so Desktop Mode works offline. Preferred method: a compressed read-only rootfs inside the OS SquashFS, mounted with an overlayfs upper/work directory. Each rootfs bundle carries a `build_id`; the overlay lives at `/userdata/funkstation/desktop/state/overlays/<build_id>/{upper,work}`. Home and `/userdata/funkstation` are outside the overlay. On first entry after an OS/desktop update, the helper creates a fresh overlay for the new `build_id`; it never reuses an old upper layer with a new lower layer. Old overlay directories hold only disposable system-layer changes; keep one previous build for rollback, then remove older ones. Fallback if overlayfs in the target kernel is unsuitable: extract a bundled `rootfs.tar.zst` once into `/userdata/funkstation/desktop/rootfs` and require about 6 GB free; after a rootfs update, extract the new bundle again while keeping home and user data. Decide with a Stage 8 prototype and measure both.
- Budget: expect about 4-5 GB uncompressed, roughly 0.8-1.3 GB extra in the compressed x86-64-v3 image (estimate; measure). This is one reason Desktop Mode is not planned for 8 GB SD-card Pi images.
- Keep home and user data outside the image lower layer: `/userdata/funkstation/desktop/home` as the Plasma home; bind `/userdata/funkstation` at the same path inside the chroot for Dolphin, the library and save folders. Add Places entries for Mods, Engines, Saves, Screenshots and Music.

**Session start and return (no reboot):**

1. User selects Desktop Mode in ES (also available from F1/Ports-style entry).
2. ES stops background music, fades to black and saves its view state.
3. Helper calls the existing `S31emulationstation suspend` path. ES exits; the supervisor waits on `/tmp/es-resume.fifo`. labwc stays alive.
4. Helper stops host network/Bluetooth services that would conflict (connman, bluetoothd), then sets up the chroot. Bind only what is needed: `/dev/dri` render/card nodes as required, `/sys`, `/proc`, `/dev/pts`, the host PipeWire/Pulse socket, `/userdata/funkstation`, and the host Wayland socket into a dedicated path under the chroot's runtime directory. Use a **private root-owned `/run` tmpfs (mode 0755)** with `/run/user/1000` owned by UID 1000 (mode 0700), and private `/tmp` and `/dev/shm` tmpfs mounts (mode 1777). Do not bind the host `/tmp` or host `/run` into the chroot: they expose `es-resume.fifo`, D-Bus sockets and other host state.
5. Inside the chroot, a fixed session script starts:
   - a private system D-Bus (root) and a private session D-Bus for UID 1000 (do not use Batocera's system-bus-as-session-bus workaround);
   - an authorization layer for the private bus: `polkitd` with pinned rules, or equivalent explicit D-Bus policy/permissions. Allow UID 1000 to perform only the listed NetworkManager, BlueZ, UPower and udisks2 actions, with a polkit agent in the Plasma session if prompts are needed. Being on a private bus does not by itself authorize a user action, and there is no logind session. Test every desktop action through this layer;
   - a minimal set of desktop services under a small supervisor: NetworkManager (with wpa_supplicant as needed), BlueZ, UPower and udisks2 where required; no systemd PID 1 and no logind;
   - KWin/Plasma via `startplasma-wayland` in its no-systemd "classic" mode, with KWin as a fullscreen nested Wayland client of labwc. No logind seat is required for the nested backend. KWin is never run as root.
6. Plasma displays a FunkStation panel with an "EmulationStation" launcher, app launcher, task switcher, tray and clock. Logging out, the panel button, or Hotkey+Start stops the session.
7. Helper kills remaining desktop processes, unmounts the chroot, restarts host connman/bluetoothd, and writes `resume` to the FIFO. The supervisor restarts ES. ES returns to the same view and resumes music.

**Balancing freedom and protection:** apps run as UID 1000. The chroot filesystem is root-owned. The user can write home, `/userdata/funkstation/mods`, saves, downloads and their documents. Engine and OS files remain root-owned. No root terminal is shown by default. A terminal opens as UID 1000.

**Offline:** the rootfs and all desktop apps needed for the core requirement are inside the image. NetworkManager does not need internet to connect to a local router. Browser, GameBanana and downloads naturally still need network.

### 8.4 Services, display and integration gaps

These are the hard parts. Each needs a Stage 8 prototype and a test before we call Desktop Mode done.

| Need | Design | Risk / test |
| --- | --- | --- |
| Network management | Stop host connman; run NetworkManager + wpa_supplicant inside the chroot's private system bus; Plasma's network applet talks to it normally. Reverse on exit. | Interface takeover/return latency; Wi-Fi credentials in two places; Ethernet/Wi-Fi switching. Test both Gaming and Desktop network screens before and after switching. |
| Bluetooth | Stop host bluetoothd; run BlueZ inside the chroot (or allow both to use the host bus if validated); BlueDevil manages devices. | Adapter state, pairing persistence, reconnect on return. "Where supported" by hardware. |
| Audio | Bind the host PipeWire/Pulse socket into the chroot; Plasma volume applet uses Pulse protocol; apps output through it. | Device visibility, volume hand-off, no double audio servers. Verify by recording in VM. |
| Display settings | KWin is nested, so KScreen cannot change the physical DRM mode. Provide a small FunkStation KCM/settings page that calls a helper for host mode/rotation/scale settings, or expose host output controls in the FunkStation panel. | Nested resolution/rotation changes must not desynchronise the host. A real KScreen physical-mode test is required. A purely virtual KScreen change is not enough. |
| Power/sleep/reboot | Return to ES for shutdown/restart/sleep in the first alpha, or add a helper bridge if reliable. | No logind; UPower/PowerDevil may show limited functions. Document honestly. |
| System settings | Real KDE System Settings for appearance, input, keyboards, locale, default apps. | KCMs that depend on logind or systemd may fail; hide or label unsupported modules. |
| Authorization (polkit) | Run `polkitd` in the chroot with rules pinned to the dedicated desktop bus, or grant explicit D-Bus policy permissions for the small service set. No logind session. Test network, Bluetooth, mount and power actions. | Without this, applets open but actions are denied or hang. Rules must not become a blanket "allow everything" policy. |
| Files, mods and engines | Dolphin starts at `/userdata/funkstation` or `mods/`; Places for library folders; Ark for archives; Spectacle writes screenshots to `/userdata/funkstation/screenshots`. Users can write `mods/`, saves, artwork, themes and `downloads/`, and can drop archives into `downloads/` or loose mod folders into a user import folder. The root-owned engine store is read-only in Dolphin. Desktop menu entries "FunkStation Mods" and "FunkStation Engines" return to Gaming Mode at the matching manager view, where install, update, repair and engine remove run through the single helper-backed UI. | Two management paths must not diverge. Test the return-to-view hand-off; no desktop write access to engines. |
| Browser sandbox | Firefox inside chroot needs user namespaces and its sandbox to work. | If sandbox cannot work, do not ship the browser with the sandbox disabled. Fix namespaces or pick a browser that sandboxes correctly. |
| GPU drivers | Host kernel drivers plus Mesa in the chroot. Bind render nodes. | Versions must match kernel/ABI; NVIDIA proprietary and hybrid laptops are not first-alpha targets. Use Mesa on Intel/AMD first. |

If the Stage 8 prototype cannot meet these points, the project returns to the owner with measured results. It will not substitute another desktop environment and call it done.

### 8.5 Desktop application set (first alpha)

File manager: Dolphin. Browser: Firefox (or a reviewed alternative if sandbox tests fail). Terminal: Konsole (UID 1000). Launcher/menu: Plasma Kickoff, plus "FunkStation Mods" and "FunkStation Engines" entries that switch to the matching Gaming Mode manager view for privileged operations. Network: Plasma NetworkManager applet. Bluetooth: BlueDevil. Display: FunkStation display page/KCM plus KScreen where useful. Audio: Plasma volume applet. System: KDE System Settings. Archives: Ark. Screenshots: Spectacle. No office suite, no PIM, no Discover software centre, no games by default.

Lightweight settings: disable Baloo indexing, disable most KWin effects and animations, do not install Akonadi, use a single panel, no widgets that need network. Measure idle RAM and startup time on a 4 GB x86-64-v3 VM; these numbers are release criteria, not guesses.

### 8.6 Other architectures

- **ARM64 (Pi 4 4 GB+, Pi 5):** possible in a later stage with an Arch Linux ARM aarch64 rootfs and the same nested KWin model. It needs a separate rootfs build, GPU/GLES tests under labwc, and memory measurements. Not claimed now.
- **Raspberry Pi 3 (1 GB):** Plasma 6, KWin, a browser and a game do not fit comfortably in 1 GB. Not supported for Desktop Mode. Revisit only if measured evidence says otherwise.
- **Baseline x86-64 (X11):** no labwc and older GPUs. The first alpha keeps Gaming Mode on this image and does not claim Desktop Mode. Later work can evaluate enabling labwc on that image after GPU tests, or another validated nested-compositor path.

---

## 9. Storage, updates, recovery, security and licensing

### 9.1 Persistence rules

User data must survive reboot, OS update, frontend restart, mode switch, engine update and crashes.

- All FunkStation state is under `/userdata/funkstation/`. `/userdata` is a separate ext4 partition from the read-only system image.
- OS updates replace `/boot` system files and the root SquashFS. They never format `/userdata`.
- Engine updates install a new version directory; the old version stays until removed by the user or a retention rule. Mod update records keep the old payload version.
- Writes use temp file + `fsync` + atomic `rename` on the same filesystem. SQLite uses WAL and a transaction per state change. A startup recovery task scans for incomplete transactions.
- Do not erase user data automatically. "Safe settings reset" resets FunkStation settings and theme selection, not mods, engines, saves or music. A full data wipe is a separate, explicit, double-confirmed recovery action.
- Backups: config export and collection export by default; OS update keeps a previous system copy when space allows (section 9.3).

### 9.2 Storage layout summary

See section 4.5 for the full tree. The required directories are present: `engines/`, `mods/`, `collections/`, `artwork/`, `themes/`, `music/`, `screenshots/`, `saves/`, `settings/`, `logs/`, `downloads/`. Additions: `desktop/` for KDE, `backups/` for recovery, and a root-owned engine store. Canonical data stays on internal storage by default; external drives are import/export sources.

### 9.3 Update system

**What we keep:** `/boot` layout, `boot.tar.xz` packaging, `.update` rename at boot, board checks, free-space checks, bootloader/firmware update hooks, and the rule that `/userdata` is untouchable.

**What we add or replace:**

- **Our own update source.** A signed static manifest on official FunkStation release hosting (for example, GitHub Releases plus a small manifest file). Never `updates.batocera.org`.
- **Signed manifests.** Ed25519 signature with an offline release key; public keys embedded in the OS. A second key slot allows key rotation. Every artifact has size and SHA-256. No MD5-only path.
- **Channels.** Stable, beta and development, each with its own manifest pointer and signing policy. Stable and beta show exact version, release notes, supported boards, checksum and warnings before the user confirms. Development builds are opt-in and clearly marked.
- **No update during play.** The daemon never applies an update while a game job or Desktop Mode is active. It can check and download in the background. ES shows "Update ready" and applies only after confirmation at a safe point.
- **Downloads resume.** HTTP range requests with checksum verification after reassembly; staging under `downloads/updates/<version>/`; enough free space is checked before download and before apply.
- **Artifact split.** GitHub release assets must be under 2 GiB per file. x86-64 images exceed that. Release automation splits images into parts under the limit, publishes a manifest with the whole-file SHA-256 and part checksums, and provides a reassembly/check script. The updater consumes the same manifest format.
- **Apply and boot commit.** Helper checks signature, board and hashes; copies a rollback copy to `/userdata/funkstation/backups/system/<old-version>/` when space allows; extracts `boot.tar.xz` via the proven Batocera flow; writes a pending-update record. Next boot increments an attempt counter on `/boot`. ES/helper marks the boot healthy when the frontend and core services start. After two failed attempts, the boot logic enters Recovery Mode instead of looping.
- **Rollback.** If a previous system copy exists, Recovery Mode can reapply it. If not, Recovery Mode can boot a safe configuration, reapply an update from USB, or collect logs. Rollback is "where feasible" because keeping a full copy costs several GB of `/userdata`; the UI must say whether rollback is available before updating. Do not claim A/B rollback until tested with power loss and broken-image cases.
- **Firmware updates.** Reuse Batocera's bootloader/EEPROM update functions only from signed FunkStation artifacts. Warn before flashing. Never auto-flash in the background.
- **Engine, desktop and application updates.** Engine updates use the engine manager (new version directory, old version retained). Desktop rootfs updates are part of a signed OS/desktop package and replace the bundle atomically; the next start uses a fresh overlay for the new `build_id`, while home and user data stay. Shipped desktop applications (Plasma, Dolphin, Firefox and the rest) update only through that signed desktop/OS release; disable their own in-app updaters inside the read-only rootfs. FunkStation's own ES, daemon and helper update with the OS. If optional Flatpak apps are enabled later, they are separate user apps with separate Flatpak updates and must be labelled separately in the UI. No shipped app silently updates itself outside this flow.
- **Release notes.** Must be visible before confirm. Store a local copy under `logs/` or `settings/` for audit.

### 9.4 Recovery mode

Goals: recover without erasing user data; never depend on a working frontend.

Entry points:

- Bootloader entry on x86 (SysLinux/GRUB menu), plus automatic entry after repeated failed boots.
- Raspberry Pi: boot counter/recovery flag file in `/boot` checked by initramfs/boot script; a flag file created from running OS, and U-Boot/firmware fallback if available. Test on hardware.

Recovery menu (text UI on console, framebuffer if practical):

1. Start Gaming Mode with normal settings.
2. Start Gaming Mode in safe mode (default theme, no startup video, no user theme, music off, daemon optional; user files untouched).
3. Reset FunkStation frontend settings and theme choice (with automatic config backup first).
4. Reapply previous system update (if backup exists).
5. Install update from USB (signed package).
6. Check filesystems and disk space (read-only checks first; repair only on confirmation).
7. Collect diagnostics to `/userdata/funkstation/logs/diagnostics-<timestamp>.tar.zst`.
8. Open a root recovery console (local only).
9. Full data reset (separate, explicit, double confirmation; not part of normal recovery).

Frontend restart is available from ES and through a helper command without reboot. Failures of the frontend should not reboot the machine automatically; `emulationstation-standalone`'s supervisor loop and the logs must show the failure, and Recovery Mode remains reachable.

### 9.5 Security model

**Untrusted inputs:** mod archives, engine archives, downloaded artwork, user themes, GameBanana metadata, network responses and external USB files.

Controls:

- **Archive validation:** path traversal, symlink/hardlink, device nodes, encrypted archives, duplicate names, decompression bombs and file-count/size/ratio limits. Inspect before extraction. Extract in staging as UID 1000.
- **No automatic code execution:** no install scripts, no `postinstall`, no shell hooks from mods or themes. Engine script files (Lua/HScript) are normal engine content; the engine runs them as UID 1000 in the namespace. The confirmation screen says that mods can contain scripts that run inside the engine.
- **No antivirus claims:** an engine mod is executable content. Scanning, if added later, is not a guarantee. The UI tells the user that mods are untrusted code, even when imported from GameBanana.
- **Read-only engine store:** engines are root-owned; mods cannot alter them. Launches mount payloads read-only.
- **Least privilege:** helper RPC accepts only fixed operations from the root ES socket, validates canonical paths under `/userdata/funkstation`, and uses `execve` with argument arrays, no shell. Desktop runs as UID 1000 inside the chroot. Root terminal is hidden by default.
- **Remote access:** disable SSH/Dropbear by default unless the owner enables it; do not ship a known default remote password. Batocera's default root password is `linux`; changing login behaviour must be checked against Samba, recovery and support scripts before release.
- **Frontend API:** do not expose ES's local HTTP API (`localhost:1234` in upstream scripts) beyond the local machine. Review endpoints before enabling any network API.
- **Updates:** signed manifest + SHA-256; TLS for transport; board and hardware compatibility checks; no unsigned apply path in release builds.
- **Logs:** redact any credentials; never log API passwords or Wi-Fi passphrases. Log imports, installs, launches, engine installs, mode switches, updates and recovery actions.
- **Themes:** data-only loader with allowlisted extensions and path containment. No executable files, scripts or external resource URLs.

Known accepted risk for v0.1: EmulationStation runs as root because that is the upstream Batocera design. Stopping untrusted code from running as root is handled by namespaces, UID drop and helper validation. Moving ES itself to UID 1000 is a later hardening project and must not block the first functional milestone.

### 9.6 Licensing and redistribution

| Component | Licence / status | What FunkStation must do |
| --- | --- | --- |
| Batocera code (v44) | LGPL-3.0-or-later; some files differ | Keep copyright/licence notices; publish corresponding source and build scripts for modified LGPL code; allow relinking as LGPL requires. Do not imply endorsement. |
| Batocera name, logos, artwork | No licence grant found for the name/logo; Batocera website content is CC BY-NC-SA | Remove Batocera branding and artwork from FunkStation. A factual "based on Batocera Linux" credit in documentation is fine; do not use its logo. |
| Batocera distribution policy | Project asks forks to stay free, no paid distribution, no ROMs/BIOS; bundled libretro components include non-commercial licences | Keep FunkStation non-commercial and free. Ship no ROMs, BIOS or copyrighted game assets. Get legal review before any paid hardware or donation model that could look commercial. |
| EmulationStation fork | MIT (plus Apache-2.0/BSD-3-Clause submodules, per package recipe) | Keep notices; publish fork source. |
| KDE Plasma / Arch rootfs | KDE code is multi-licensed (GPL/LGPL families); Arch packages each keep their own licences | Include source offers/licence texts, SBOM, and a written offer as needed. Use "KDE Plasma" only as a factual description; no KDE branding or logo. |
| Psych Engine / Extra Keys / Kade / Codename | Apache-2.0 (Codename excludes name, logo and FNF assets in NOTICE) | Keep NOTICE/LICENSE. Codename's README asks not to release the whole engine on platforms; get legal clarity before redistributing it. |
| Leather Engine | GPL-3.0-or-later | Copyleft source/notice duties if distributed. Deprecated upstream. |
| Funkin' V-Slice code | Apache-2.0; FNF name/logo are trademarks | Code may be used with notices; no trademark licence. |
| FNF assets, art, audio, music | All Rights Reserved (FunkinCrew); assets repo explicitly forbids public redistribution | Never bundle FNF assets or music in redistributable images, repository or releases unless documented written permission exists. No engine build containing them. Prioritise original FunkStation artwork; users import their own content. Acceptance-test assets stay outside the repository and images. |
| B-Side, Manny Edition and other fan mods | Each mod's GameBanana licence; default CC BY-NC-ND 4.0; underlying FNF compositions still apply | Do not bundle or re-host. Download from the source on user request; show the mod's licence and creator. |
| GameBanana content | Platform licence only; each mod's licence stays with its author | Download via official `/dl/` links when the user asks; do not mirror. Credit and link back. |
| Boot reference GIF | Owner-supplied; provenance not documented; contains FNF-like characters | Reference only. Recreate with original/licensed characters and fonts; record licences. Do not ship the GIF. |
| Project licence for new FunkStation code | Proposed: GPL-3.0-or-later for new components, inherited files keep their licences | Final choice and notices to be reviewed before the first public source release. |

Additional legal work before release:

- Written legal review of engine redistribution and bundled FNF assets.
- Documented written permission for any copyrighted FNF asset or music before it enters any redistributable image; otherwise it stays out.
- Asset manifest and automated policy check (filenames, hashes, signatures) before every release.
- Written confirmation or replacement of the boot-reference characters and Ducky mascot.
- Source and licence bundle for Batocera, Buildroot, KDE/Arch packages and all engines. This is an LGPL/GPL obligation, not optional.
- Clear user-facing notice: FunkStation is an independent project, not affiliated with or endorsed by The Funkin' Crew, Batocera or KDE e.V.

**No legal advice is given here.** These are engineering findings from primary project texts.

---

## 10. Hardware targets, images and Raspberry Pi 3

### 10.1 Image variants and support matrix

First alpha scope is x86-64-v3 plus Raspberry Pi 3. Baseline x86-64 is an important target and is built and tested alongside x86-64-v3 from Stage 2; it is not dropped and x86-64-v3 is not the only PC architecture. Pi 4 and Pi 5 are added only when built and tested. If a target fails, it is documented as unsupported; it is not silently dropped.

| Image / board | Architecture | Display stack in Batocera 44 | Gaming Mode target | Desktop Mode (KDE) | FNF engines | Status today |
| --- | --- | --- | --- | --- | --- | --- |
| **x86-64-v3** (`zen3`, modern PCs/laptops with AVX2-class CPUs) | x86-64 | labwc Wayland + XWayland | Primary target, first alpha | **Planned**, first alpha; PoC in one VM (keyboard input, `/userdata` write, 4 switches; audio and pointer not verified; see `poc/kde-labwc/RESULT.md`) | x86-64 adapters tested first | Image untested; PoC result in `RESULT.md` |
| **x86-64 baseline** (older PCs) | x86-64 | Xorg/Openbox (no labwc) | **Important target; built and tested from Stage 2** | **Not claimed**; Stage 8 evaluation | x86-64 adapters tested on baseline too | Untested |
| **Raspberry Pi 3** (`bcm2837`, Pi 3 Model B/B+) | AArch64 | labwc, GLES2 | **Gaming Mode roadmap target, first alpha** | **Not supported** | **Unverified** | Untested; physical tests required |
| **Raspberry Pi 4** (`bcm2711`, 2/4/8 GB) | AArch64 | labwc, GLES3 | Target, before stable | Deferred; evaluate on 4 GB+ | Unverified (Codename ARM64 experiment) | Untested |
| **Raspberry Pi 5** (`bcm2712`, 4/8/16 GB) | AArch64 | labwc, GLES3 | Target, before stable | Deferred; strongest ARM64 candidate | Unverified | Untested |

Each target gets its own image. There is no single "universal" image. Pi 3 Model B/B+ are 64-bit capable; the Batocera 44 `bcm2837` image is AArch64 and the build wiki confirms the 64-bit build for Pi 3. Physical testing is still required before any support claim.

### 10.2 Raspberry Pi 3 limits

- CPU: four Cortex-A53 cores, 1 GB RAM shared with the GPU. No Vulkan-class GPU; VideoCore IV supports OpenGL ES 2.0 for ES. This is much slower than any x86-64 test VM.
- Storage: SD card or USB. Random I/O is slow; archive extraction, database writes and desktop startup must be light.
- Splash: must use the 720p H.264 variant and the existing `drm-copy` hardware decode path; the 1080p master is for x86-64.
- FNF engines: no released Linux ARM64 binary has been found; Codename's ARM64 work is newer than its release and tested only in CI (per project sources). HaxeFlixel/OpenGL ES behaviour, VLC video playback, audio latency, input latency and 1 GB memory pressure all need real hardware tests. Until then, FNF engines on Pi 3 are **unverified**, and the UI must show that state.
- KDE Plasma: not supported on 1 GB. Do not ship the desktop rootfs on Pi 3 images.
- Testing: QEMU `virt` can test that an AArch64 image boots and runs basic services. It cannot prove Raspberry Pi firmware, VC4 graphics, USB, audio, wireless, thermal behaviour or speed. Mark QEMU ARM64 results "simulated"; physical Pi 3 testing is a separate gate.

---

## 11. Build requirements, CI and the test lab

### 11.1 Current machine audit (2026-12-22)

| Resource | Found | Needed for real work | Result |
| --- | --- | --- | --- |
| OS | Windows, Git Bash | Linux build host (Ubuntu 26.04 container) with KVM for test VMs | Not suitable as primary builder/lab |
| CPU | Intel i5-6300U, 2 cores / 4 threads | 8+ fast cores recommended; 16+ for CI builder | Too slow for full images |
| RAM | 8 GB (8,476,192,768 bytes) | 8 GB minimum for Batocera, 16 GB+ recommended, more for MAME; plus VM memory | Not enough to build and test at once |
| Disk free | about 8.4 GB on C: (after temporary PoC files) | 80 GB for Pi 3; about 165 GB for x86-64; 80-250 GB per platform | **Hard blocker for images** |
| Virtualisation | Firmware virtualisation and SLAT enabled; Hyper-V feature state could not be read without elevation | KVM on Linux host | Not provisioned |
| Docker / Podman | Not installed | Docker (official Batocera build path) | Missing |
| QEMU | Portable QEMU 11.2.0 in a temp folder; TCG works, WHPX unavailable | x86-64 KVM and ARM64 QEMU | TCG-only VM usable for small PoC |
| WSL | `wsl` command exists; no distro provisioned; needs admin and reboot | Optional local Linux environment, but disk/RAM still insufficient | Not usable |
| Tools present | git, curl, Python 3.12, Node, npm, Bun; portable QEMU; Pillow, paramiko, pyfatfs; internet access to GitHub/Batocera | — | Usable for editing, tests of scripts and documentation; QEMU TCG for small VMs |
| GitHub | Connected account `Flareon0703` (`github_hyades-prine`); no repository created | Create repo only after owner confirmation | Repo not created |

We did not install system software, change Windows features or alter the host. Portable QEMU and Python user packages live in the user profile/temp. No isolated lab exists yet. A local QEMU TCG VM ran the official Batocera 44 x86-64-v3 image and the KDE PoC; see `poc/kde-labwc/RESULT.md`.

### 11.2 Required build and test host

Minimum for the project lab:

- Native Linux x86-64 host (Ubuntu 26.04 LTS recommended), 16+ CPU cores, 64 GB RAM, 1 TB NVMe free, wired network. 32 GB RAM and 512 GB disk can work for one image at a time with tight management, but not for parallel x86-64 + ARM builds + VMs.
- Docker Engine for the official Batocera build container; KVM enabled; QEMU full system for x86-64 with OVMF/SeaBIOS; QEMU AArch64 for ARM smoke tests.
- A remote build machine or self-hosted GitHub Actions runner is acceptable. A cloud VM with this size costs money; do not rent one without owner authorisation.
- Storage plan: Batocera download cache, one output tree per board, ccache, VM images, release artifacts. Use separate disks or directories and clean old build outputs on a schedule.

**Free and existing environments investigated (2026-12-22, no money spent):**

- **Existing laptop:** only the small portable-QEMU TCG VM path works here; disk and CPU are not enough for full images.
- **GitHub Actions standard hosted runners:** free and unlimited for public repositories (4 vCPU, 16 GB RAM, 14 GB SSD); private GitHub Free includes 2,000 minutes/month. The 14 GB SSD is too small for full Batocera images. Larger runners are paid. Public repo creation waits for owner confirmation.
- **GitHub Codespaces Free:** 120 core-hours/month and 15 GB-month storage; default machine 2 cores, 8 GB RAM, 32 GB storage. Still too small for full images; usable for development and component builds after the GitHub gate.
- **Oracle Cloud Always Free:** ARM64 Ampere A1 with 2 OCPUs and 12 GB RAM total, 200 GB block/boot storage, 5 backups; two 1/8-OCPU AMD micro VMs. Requires phone and credit card; A1 capacity and idle reclamation limits apply. It is ARM64, not a native x86-64 Batocera builder, and needs owner consent.
- **Owner-provided Linux hardware:** preferred if available. Free options for component checks are useful, but none replaces a full x86-64 image builder. No paid cloud is proposed. Details: `STAGE-2-REVISION.md` section 3.

### 11.3 Dependencies and inputs

| Dependency | Needed for | Owner / stage |
| --- | --- | --- |
| Linux build/test host with Docker, KVM and QEMU (section 11.2) | Every image build, VM test and release | Owner provisioning or authorised cloud cost; Stage 2 gate |
| Batocera 44 source and pinned Buildroot/ES revisions (section 2) | Base OS and frontend fork | Team; Stage 2 import |
| Ubuntu 26.04 Batocera build container (public/upstream) | Reproducible Buildroot environment | Team; Stage 2 |
| Pinned Arch Linux package snapshot and rootfs build container | Offline KDE Desktop Mode, SBOM, licences | Team; Stage 8 |
| Offline signing key (Ed25519) and public keys in image | OS/desktop update integrity | Owner holds private key; Stage 3 format, Stage 12 releases |
| GameBanana project app/account, or written confirmation of public-client rules | Mod browser search/auth | Owner account; Stage 7 |
| Physical Raspberry Pi 3/4/5, controllers, older x86-64 PC | Hardware acceptance tests and performance | Owner/team; Stage 11 |
| Legally owned FNF assets or written permission for acceptance tests | Real engine + real mod test | Owner/legal; before engine acceptance gate |
| Written licence review of engines, assets, fonts and KDE/Arch redistribution | Public releases | Owner/legal; before first public release |

### 11.4 Repository layout (Stage 2, not created yet)

```text
FunkStation/
  README.md  BUILDING.md  INSTALLATION.md  CONTRIBUTING.md  CHANGELOG.md
  LICENSE  NOTICE  THIRD_PARTY_ACKNOWLEDGEMENTS.md
  configs/funkstation-*.board
  board/funkstation/{x86,broadcom}/...
  package/funkstation/{core,es,helper,desktop,update,theme,splash,setup}/
  python-src/funkstation/...
  frontend/emulationstation/             (subtree of the ES fork, with history)
  docs/preflight/
  docs/reference/boot-sequence/
  docs/user/  docs/developer/
  tools/{desktop-rootfs,release,assets}/
  tests/{unit,integration,vm,fixtures}/
  .github/workflows/  .github/ISSUE_TEMPLATE/
```

Fork strategy:

- Importer preserves Batocera 44 history and adds an `upstream` remote. FunkStation changes stay in clear commits on a protected main branch. Upstream Batocera merges happen on a schedule, not by force-pushing.
- Buildroot remains a pinned submodule. FunkStation packages live in the external tree, so most changes do not touch the submodule.
- EmulationStation is imported as a subtree with history and built by a FunkStation package; upstream ES fixes can be merged from Batocera's ES repository.
- No public GitHub repository is created until the owner explicitly confirms the account and permissions. The connected account is `Flareon0703` (`github_hyades-prine`). Stage 2 can start with a local repository after plan approval; remote creation and visibility wait for that explicit confirmation. No secrets, API keys, access tokens, build outputs, private keys or unlicensed assets go into Git. Release binaries live in Releases (split below 2 GiB per asset), not in Git.

### 11.5 GitHub Actions

**Hosted runners (public repo):** 4 vCPU, 16 GB RAM, 14 GB guaranteed SSD. Standard hosted runners are free and unlimited for public repositories; larger runners are paid. The 14 GB SSD is not enough for full image builds. Public repository creation is gated by owner confirmation. GitHub Codespaces Free and Oracle Always Free were also evaluated; neither is a full x86-64 image builder (section 11.2). Use hosted runners for fast, frequent checks:

1. **Validate:** Python lint/type checks, unit tests (archive checks, path containment, manifest schema, adapter rules, playlist logic, update signature verification with test keys), shell syntax checks, JSON/XML validation, documentation link checks.
2. **Frontend build:** configure and compile the ES fork on Linux with its real dependencies; run C++ unit tests and startup smoke tests where possible.
3. **Assets:** verify image dimensions, formats, font licences, no prohibited binaries/scripts in themes, checksums for theme packs.
4. **Policy/licence checks:** banned filenames/content patterns (FNF assets, keys, large binaries), SBOM diff, generated licence notices.
5. **Small package builds:** Buildroot defconfig generation and selected package builds in Ubuntu 26.04 container if they fit within disk limits. Check disk free first and skip, do not fake success.

**Self-hosted runner (required for real images; or an owner-provided Linux builder; no paid cloud without approval):** labelled `funkstation-builder`, ≥16 cores, ≥64 GB RAM, ≥500 GB free SSD, Docker, KVM. Workflows:

- Nightly or manual: `x86_64-v3` full build and VM boot smoke test; later `bcm2837`, `x86_64`, `bcm2711`, `bcm2712` matrix.
- Release candidate: full clean builds from tags, generate images, SHA-256, signatures, SBOM, split assets under 2 GiB, publish draft release for manual verification. Never auto-publish stable.
- VM integration tests on runner: x86-64 KVM (fast). ARM64 tests use QEMU TCG (slow, smoke only).

If no owner-provided builder or self-hosted runner exists, full image builds wait. Do not pretend hosted CI built them.

### 11.6 Isolated test lab

**Hypervisor:** Linux KVM host, snapshots for clean-state tests. All test files and VM disks live under an isolated lab directory outside Git, with a separate temp directory for profiles and screenshots.

**VM profiles:**

| Profile | Spec | Purpose |
| --- | --- | --- |
| x86-low | x86-64-v3, 2 vCPU, 2 GB RAM, 32 GB system disk, software GL | Low-resource gaming UI, memory and UI frame rate, Desktop Mode survival (expected slow). |
| x86-modern | x86-64-v3, 4 vCPU, 4-8 GB RAM, 64 GB system disk plus a 32 GB data disk, virtio-gpu GL where available | Normal Gaming Mode, engine launch, Desktop Mode, switching, updates, rollback and multi-version tests. |
| x86-baseline | x86-64-v2 CPU model, 2 vCPU, 4 GB RAM, 48 GB disk, BIOS and UEFI variants | Baseline image and boot modes. |
| arm64-virt | QEMU `virt`, Cortex-A72/A76 model, 1-2 GB RAM and 4 GB variants, 24-32 GB disk | AArch64 image boot and service smoke tests. **Not** Raspberry Pi proof. |

Virtual disks are sparse. The extra data disk holds the update rollback copy and multi-version fixtures, so rollback tests do not fail just because the system disk is full.

**Harness:** Python + pytest driving QEMU via QMP and SSH:

- start VM with serial log to file, user-mode networking with fixed SSH port, QMP Unix socket;
- screenshot via QMP `screendump`;
- keyboard through QMP `send-key`; mouse/pointer through QMP input events; controller testing first via USB passthrough of a physical pad on the Linux host, plus documented manual steps;
- audio capture via QEMU `-audiodev wav` so music stop/resume and engine audio can be checked from the WAV file, not by listening only;
- wait for boot markers written to serial/log (kernel timestamp + ES marker) to measure boot time without guessing;
- collect `/userdata/funkstation/logs/`, `dmesg`, ES logs, service logs, `df`, `free`, process list and screenshots into a timestamped test bundle;
- set persistent storage files inside the VM, reboot, update, switch modes, crash/restart, and verify the same files and hashes remain;
- use snapshots for fast re-runs and one clean "first boot" run per firmware.

**Test report format:** feature, environment (VM profile or physical model), procedure, expected, actual, pass/fail, log paths, known issues. Keep reports under `docs/testing/` in Stage 11, not in the preflight.

**Real-hardware testing (required later):** Raspberry Pi 3 Model B/B+ with adequate SD/USB storage, Pi 4 and Pi 5, one older x86-64 test PC, one controller. Board photos/screenshots and measurements belong in the report. A test on a Pi 4 does not prove Pi 3; a test in QEMU does not prove any Pi.

**Limits:** QEMU software GL does not represent GPU performance or video decode on real hardware. VM measurements prove function and relative regressions only. KDE Desktop Mode in nested KWin under QEMU software GL is slow; functional pass and RAM usage are still meaningful, frame rate is not.

---

## 12. Testing and acceptance plan

The KDE PoC verified only a minimal Desktop Mode entry/exit with keyboard input to a Konsole window in one VM (`poc/kde-labwc/RESULT.md`); the acceptance criteria below are not yet verified for a FunkStation image. This is the verification plan for later stages.

| Acceptance item | Planned verification | Environment |
| --- | --- | --- |
| Genuine bootable OS | Flash raw image to VM disk; UEFI and BIOS boot; verify kernel, squashfs, /userdata creation | QEMU; physical x86; Pi hardware |
| Baseline x86-64 | Build baseline image; boot in QEMU with a CPU model without AVX2 (BIOS and UEFI); Gaming Mode/ES works; no illegal instruction; physical old PC when available | QEMU + physical |
| Gaming Mode / carousel / custom frontend | Clean boot, keyboard and controller traversal of all six categories, screenshots at 720p/1080p/1440p | QEMU + physical |
| Visual identity | Review the final theme, logo, fonts, icons, startup art and licences | Review + VM screenshots |
| Mod library / mod management | Import, inspect, install, rename, edit, artwork, collections, favourite, multiple versions, repair, uninstall; verify engine files unchanged and saves retained | QEMU, physical |
| Engine manager | Install at least one real x86-64 engine through the manager, launch, switch versions, confirm dependency checks | QEMU + physical |
| Real test mod | Install and launch a real test mod in a real engine with legally supplied assets; verify gameplay starts and audio/video work; capture log and screenshot | QEMU with GL; physical strongly preferred |
| Keyboard / controller | Keyboard navigation; physical controller navigation, confirm/cancel, hotkeys; controller disconnect handling | QEMU USB passthrough + physical |
| Audio / BGM handoff | BGM plays across categories; stops before engine audio starts; resumes after exit; record and inspect QEMU WAV; pause/resume, next/prev, shuffle, repeat, volume | QEMU audio capture + physical |
| Desktop Mode / KDE Plasma | Enter Desktop Mode from ES without reboot; open Dolphin, browser, Konsole, System Settings; network, Bluetooth, audio, display bridge tests; logout returns to ES and resumes music | x86-64-v3 QEMU first; physical x86-64-v3 |
| Shared user data | Create files in mod library from Desktop Mode, see them in Gaming Mode; edit save in engine, verify persists after switch/reboot | QEMU |
| Offline functionality | Disable network; reboot; use Gaming Mode, installed mods/engines, saves, themes, cached artwork, music, controllers; verify Desktop Mode starts offline | QEMU |
| Persistence | Reboot, update, frontend restart, mode switch, engine update and crash tests; hash user files before/after | QEMU |
| Updates / recovery | Signed/unsigned rejection, tamper detection, interrupted download, free-space failure, rollback/recovery, safe mode, settings reset, power-loss during apply, repeated failed boot | QEMU; physical |
| Pi 3 / Pi 4 / Pi 5 | Boot, Gaming Mode, ES responsiveness/frame rate at 720p, RAM, audio, storage, thermals and engine/mod tests where claimed; results recorded in an honest compatibility matrix | Physical hardware (QEMU ARM64 is smoke only) |
| Release images | Boot raw image and ISO (if produced) from release assets after reassembly; compare SHA-256; clean install | QEMU + physical |
| Docs / repo / CI | README, BUILDING, INSTALLATION, CONTRIBUTING, CHANGELOG, licences, issue templates, CI green, documentation site | GitHub + docs |

A failed item blocks the stable label. A limitation that cannot be solved must be documented in release notes and the support matrix, not hidden.

---

## 13. Risks and unresolved items

| # | Risk / unknown | Impact | Likelihood | Mitigation / decision point |
| --- | --- | --- | --- | --- |
| R1 | No Linux build/test host with enough capacity | Blocks full image builds and tests | Certain today | Use owner-provided Linux hardware or approved free-tier checks for component work; no paid cloud without approval. Start Stage 2 with builder-independent work; image builds wait if no builder exists. |
| R2 | KDE chroot integration gaps: private system bus and polkit authorization, NetworkManager/BlueZ takeover, PipeWire, display bridge, browser sandbox | Desktop Mode incomplete or unstable | High | Stage 8 spike with time-boxed prototype; test each row in section 8.4; if it fails, report to owner. No substitute desktop. |
| R3 | FNF asset copyright and engine packaging | Blocks bundled engines/music; acceptance test needs user assets | High (legal) / Certain (assets are ARR) | No copyrighted FNF assets/music in repo, images or releases without documented written permission; CI policy checks and asset manifest; original FunkStation art first; user-import path; asset-free engine builds; legal review; owner supplies test assets outside the repo with provenance. |
| R4 | Reference GIF characters and mascot rights | Blocks release artwork | Medium | Recreate with original/licensed characters; record provenance; owner confirms mascot rights. |
| R5 | ARM64 FNF engine has no released, tested build | Pi 3/4/5 FNF support unproven | High | Build Codename for ARM64 in Stage 5 experiment; test memory/GL/audio on hardware; keep status unverified until it passes. |
| R6 | Pi 3 1 GB RAM, GLES2, slow storage | Poor performance or engine OOM | High | 720p splash, 720p UI no heavy shaders, no KDE, small asset cache, test physical hardware; document limits. |
| R7 | Baseline x86-64 has X11; KDE nested design needs labwc | Older PCs lack Desktop Mode at first | High | Keep baseline x86-64 as an important Gaming Mode target and build/test it from Stage 2; Desktop Mode stays unclaimed until Stage 8 evaluates labwc or another nested-compositor path on baseline GPUs. Never narrow the project to x86-64-v3 only. |
| R8 | Buildroot/Batocera/ES upstream drift | Rebase cost and regressions | Medium | Pin v44 branch; keep fork changes in external packages/subtree; scheduled upstream merges; CI after each merge. |
| R9 | Update rollback storage and boot interruption | Bricked update or data loss | Medium | Signed manifest, atomic staging, boot try counter, recovery mode, optional previous copy; power-loss tests. |
| R10 | GameBanana has no documented search endpoint or published rate limit | Browser limitations or blocking | Medium | Register app; use documented Core endpoints; self-imposed throttling/backoff/caching; do not depend on undocumented endpoints without confirmation; local filters as fallback. |
| R11 | ES runs as root upstream; default root password in Batocera | Privilege escalation if launch/import isolation fails | Medium | Engines/mods/desktop as UID 1000; helper RPC allowlist; disable remote login by default; no scripts from mods/themes; test namespace escapes. |
| R12 | GitHub release 2 GiB per asset; x86 image > 4 GiB; hosted runner disk 14 GB | Cannot publish or build as naive pipeline | Certain | Split verified release assets + manifest; self-hosted builder + QEMU lab; document limitations. |
| R13 | Arch rootfs update and licence/SBOM maintenance | Unpatched desktop packages; large image | Medium | Pin package snapshots; rebuild rootfs with OS release; SBOM and licence bundle; update tests; image size budget. |
| R14 | Boot splash deadlock or long boot | OS appears hung or boot slows | Medium | Start ES in parallel; timeouts; skip key/controller; poster fallback; boot-time measurement gate. |
| R15 | Batocera API/menu assumptions hidden in configgen | FunkStation launch fails for other systems | Medium | Keep Batocera configgen for Other Games; custom FNF path separate; regression-test at least one Batocera system/port. |
| R16 | Public GitHub repository or push before the owner confirms account and permissions | Governance/trust breach | Certain if ignored | Local repository only after plan approval; no remote creation or push until explicit written confirmation of account, visibility, permissions and licence. |
| R17 | x86-64-v3 assumptions leak into shared code or packages | Baseline x86-64 PCs fail with illegal instructions or missing packages | Medium | Build and test both x86-64 boards from Stage 2; no global v3 compiler flags; baseline QEMU runs with a pre-AVX2 CPU model; documented support matrix. |

### Open questions not blocking Stage 2 coding, but blocking later gates

1. Does the owner have rights to the reference art, the Ducky mascot and any planned fonts? Which final characters should replace FNF-like characters?
2. What legally owned FNF assets or written permissions can be used for the real engine acceptance test? They must not be committed to the repo.
3. Which physical Raspberry Pi, controllers and x86-64 machines are available? Who runs physical tests?
4. Will the owner approve a small GameBanana app registration under a project account, and which contact/account should own it?
5. Will the project be strictly non-commercial (matching Batocera and its non-commercial components)? This affects hosting, donations and any hardware distribution.
6. Is a paid cloud builder authorised if no suitable local Linux machine exists? No money will be spent without explicit approval.

---

## 14. Stage plan after approval

Stages follow the master prompt. Each stage ends at a gate; a later stage does not start until the earlier gate is met.

| Stage | Rough effort | Main deliverables | Exit gate / evidence |
| --- | --- | --- | --- |
| **1. Technical preflight** | Done | This document, boot reference notes, baseline audit, KDE PoC and six-condition revision | **Approved with conditions; conditions addressed in `STAGE-2-REVISION.md`; revised Stage 2 awaits approval.** |
| **2. Repository and OS foundation** | M: 2-3 pw | Local repository (remote only after GitHub confirmation); external tree; `funkstation-x86-64-v3`, `funkstation-x86-64` (baseline) and `funkstation-bcm2837` board configs; package skeletons; first dev images when a builder is available; CI fast checks; asset-policy check; Stage 2 report | Local repo exists; remote gate respected; defconfigs generate; x86-64-v3 and baseline images boot to Gaming Mode in QEMU (baseline without AVX2); Pi 3 image boots in QEMU virt (simulated) or physical; CI checks pass; no paid cloud; no copyrighted FNF assets or music. |
| **3. Core operating system** | M: 2-3 pw | Branding removal, hostname/identity, `/userdata/funkstation` creation and permissions, helper service, daemon skeleton, setup wizard data model, secure defaults, signed update manifest format, boot marker/recovery skeleton, first-boot setup | Cold boot creates storage; setup flag persists across reboot/update; reboot/frontend restart keep files; helper rejects invalid jobs; signed-manifest test vectors pass. |
| **4. Gaming Mode** | L: 4-6 pw, plus 2-4 pw art/theme production | ES fork, six-category carousel, FunkStation default theme, mod card/detail views, theme loader restrictions, controller/keyboard navigation, first-time wizard UI | Screenshots at three resolutions; all categories reachable by keyboard and controller; no dead buttons; theme loader rejects scripts/traversal; startup usable in QEMU. |
| **5. Engine manager** | L: 3-5 pw x86-64; +2-4 pw ARM64 experiment | Adapter schema, two-socket launch path, engine store, download/import source, root-owned promotion, per-mod namespace launcher, UID drop, launch/exit events, first real engine adapter (x86-64); optional Wine spike only after the native path | Psych Engine 1.0.4 (or approved alternative) installed through manager and launches a real test mod on x86-64-v3 VM; engine files read-only; saves isolated; log proves process UID and mounts. ARM64 experiment starts separately. |
| **6. Mod manager** | M/L: 3-4 pw | Import pipeline, archive safety, detection with confidence, install/uninstall/update/repair, versions, metadata, artwork, collections, favourites, saves profiles, library rebuild | Unit tests for malicious archives; real mod install/launch/uninstall; engine untouched; saves kept; update rollback; repaired library from `mod.json`; physical checks where available. |
| **7. GameBanana** | S: 1-2 pw (plus wait for GameBanana reply) | Registered app if approved, documented API client, browse/detail/screenshots, rate limiter/cache, download/resume, import, update checks, offline behaviour, NSFW/withheld filtering | Live read tests within limits; offline mode keeps local library; interrupted download resumes and verifies; no credentials in repo; attribution/licence shown. |
| **8. Desktop Mode** | L/XL: 3-6 pw for x86-64-v3 after the PoC; high uncertainty, may take longer | Pinned Arch rootfs recipe/SBOM; bundled offline rootfs with build-ID overlays; privilege-dropped namespace/pivot_root rootfs; private `/run`/`/tmp`; polkit/D-Bus authorization; nested KWin in labwc; ES suspend/resume; private-bus services; network/Bluetooth/audio/display bridges; desktop manager-return entries; Dolphin/browser/Konsole/System Settings; desktop panel return action | On x86-64-v3: enter and leave Desktop Mode without reboot; real KDE apps launch; network, Bluetooth, audio and display tests pass through authorization; user data shared; works offline; logs clean. KDE is not claimed elsewhere. |
| **9. Audio and animations** | L: 3-5 pw | Music queue/repeat/shuffle/pause/prev/next/playlists/import; engine launch handshake; Desktop Mode handoff; high-res recreated startup art; 1080p/720p intros; skip; poster; shutdown/restart; optional sound | BGM stops before engine audio and resumes; WAV captures confirm; all controls pass; measured boot time gate; video plays on x86 VM and physical Pi 3; skip works; shutdown never hangs. |
| **10. Expansion** | S: 1-2 pw for first wiring | "Other Games" backed by Batocera systems/ports; adapter boundary for future launchers; regression test with one Batocera system | A Batocera system launches from Other Games; FNF features unaffected; documentation of extension API. |
| **11. Testing and optimisation** | L: 4-6 pw, overlaps stages 4-10 | Full VM matrix, physical Pi 3/4/5 and PC tests, controller tests, audio/visual measurements, update/recovery failure injection, performance, regression suite, test reports, docs site | Acceptance table passes or limitations are documented; no critical data-loss defect; RAM/CPU/boot/storage targets measured on each claimed target. |
| **12. Release** | M: 1-2 pw per release cycle, plus 4-8 pw of feedback fixes across alpha to RC | Alpha, beta, RC, stable; release notes with features/fixes/known issues/architectures/install steps; split release assets; SHA-256; optional ISO if tested; docs site; changelog | Stable only after acceptance tests pass. Unsigned, broken or untested images are never published. |

**Effort basis and uncertainty.** `pw` means person-weeks for one experienced developer. `S` is up to about 2 weeks, `M` about 2-4, `L` about 4-6, `XL` 6 or more. These are early planning ranges, not commitments. The KDE PoC lowers the basic integration risk, but full Desktop Mode work (services, authorization, offline rootfs, updates) remains substantial. A first pass to release candidate across the claimed targets is roughly **35-55 person-weeks**; KDE integration, ARM64 engine work, legal review or missing hardware can add large delays (budget +10-20 pw or more in a bad case). Art, animation, legal review, owner provisioning and hardware availability are only partly included; they often dominate calendar time. Parallel contributors can shorten calendar time, not total effort. **Critical path:** owner-provided builder or approved free-tier checks -> Stage 2 -> Stage 3 -> Stages 4/5/6 -> Stage 8 (prototype from late Stage 4) -> update/recovery + Stage 9 -> Stage 11 -> Stage 12. GameBanana, the Wine spike and the ARM64 engine experiment can run in parallel.

Suggested order of first real milestones:

1. Confirm GitHub account/permissions and the builder path; start Stage 2 with builder-independent work (local repo, external tree, board configs, CI definitions).
2. Unmodified Batocera 44 boots in the local QEMU TCG lab (already used for the PoC; baseline measurements).
3. Build and boot x86-64-v3 **and baseline x86-64** dev images to Gaming Mode; build the Pi 3 image and run QEMU smoke tests (physical Pi 3 tests follow when hardware is available).
4. Branded FunkStation dev image boots to original ES with new storage layout.
5. ES carousel and first engine launch.
6. Update/recovery before public alpha.
7. Productize KDE Desktop Mode in Stage 8 from late Stage 4 onward, because it still has the longest unknown path.
8. ARM64 engine experiment in parallel with x86-64 engine work, but without blocking x86-64.

---

## 15. Required modifications summary

To make the plan concrete, these are the expected changes to the Batocera 44 base:

**Board/config layer**

- Add `configs/funkstation-x86_64-v3.board` (from `zen3`), `funkstation-x86_64.board` (baseline, no v3 flags), `funkstation-bcm2837.board`, `funkstation-bcm2711.board`, `funkstation-bcm2712.board`. Build and test both x86-64 boards; never make x86-64-v3 the only PC target.
- Rename hostname/issue/identity; remove Batocera logos and default splash assets from installed targets.
- Enable required utilities for helper (`util-linux` namespace tools or direct syscalls), evdev input helper, signing/verification dependency.
- Decide overlayfs support for the desktop rootfs on x86-64-v3 kernel.

**External packages (`package/funkstation/...`)**

- `funkstation-core` (daemon, metadata generator, init script).
- `funkstation-es` (builds ES fork instead of unmodified Batocera ES; installs theme/wizard wiring).
- `funkstation-helper` (root service, namespace launch, session, update/recovery).
- `funkstation-theme` (data-only assets, fonts, sounds, playlists template).
- `funkstation-splash` (intros, posters, skip helper, overrides Batocera splash assets).
- `funkstation-desktop` (x86-64-v3 only: rootfs bundle, session scripts, desktop icon). Stage 2 carries only the PoC scripts and evidence; full integration is Stage 8.
- `funkstation-update` (manifests, scripts, recovery UI, boot hooks).

**Frontend subtree**

- Add FunkStation home/carousel and views.
- Extend `AudioManager` for queue controls and mode/game handoff.
- Add setup wizard and theme data extensions.
- Keep upstream Batocera system launching intact for "Other Games".
- Add daemon/helper clients with timeouts and offline-friendly errors.

**System scripts and overlays**

- Rebrand boot/init text; set `funkstation` hostname; keep licence notices.
- `S31emulationstation` / supervisor hooks for Desktop Mode and launch events.
- `S28splash` integration for FunkStation intro, timing marker, skip helper, fallback.
- Storage init to create `/userdata/funkstation/*`, migrate nothing automatically, preserve existing folders.
- Disable remote login by default; review Batocera root-password dependencies.
- Recovery/boot-state hooks.

**Not planned**

- No new emulator framework; keep Batocera emulators and ports for Other Games.
- No second desktop environment.
- No bundled ROMs, BIOS, FNF assets, fan mods or copyrighted music.
- No native KF6/Plasma rebuild in Buildroot for the first alpha.
- No Wine wrapper in the first alpha. A Windows-only engine may be evaluated later as unverified x86-64 compatibility only.

---

## 16. Source index

Primary sources checked on 2026-12-22 unless stated.

### Batocera

- Batocera 44 source: https://github.com/batocera-linux/batocera.linux/tree/44
- Batocera changelog (v44 "Malachite"): https://github.com/batocera-linux/batocera.linux/blob/44/batocera-Changelog.md
- Batocera build guide: https://wiki.batocera.org/compile_batocera.linux
- Batocera download and image list: https://batocera.org/download
- Batocera licence wiki: https://wiki.batocera.org/license
- Batocera license notice: https://github.com/batocera-linux/batocera.linux/blob/44/LICENSE-NOTICE
- Batocera EmulationStation: https://github.com/batocera-linux/batocera-emulationstation/tree/04b2a9e6cee66e1b89434b8a2cfa23d952875e53
- Batocera update script: `package/batocera/core/batocera-scripts/scripts/batocera-upgrade` in the v44 tree
- Batocera splash scripts: `package/batocera/core/batocera-splash/` in the v44 tree
- Batocera ES service and supervisor: `package/batocera/emulationstation/batocera-emulationstation/` in the v44 tree
- Batocera boot config and storage: `package/batocera/core/batocera-system/batocera-boot.conf`, `board/batocera/fsoverlay/etc/init.d/S11share`

### KDE and desktop integration

- KDE Plasma release schedule: https://community.kde.org/Schedules/Plasma_6
- KDE "going all in on Wayland": https://blogs.kde.org/2025/11/26/going-all-in-on-a-wayland-future/
- KWin session code: https://github.com/KDE/kwin/blob/master/src/core/session.cpp
- KDE packaging recommendations: https://community.kde.org/Distributions/Packaging_Recommendations
- Buildroot KF5 package directory: https://github.com/buildroot/buildroot/tree/master/package/kf5
- Batocera Unofficial Add-Ons KDE Plasma Desktop docs: https://batoaddons.app/docs/system-utilities/kde-plasma-desktop
- Plasma workspace session notes: https://github.com/KDE/plasma-workspace/blob/master/startkde/README.md

### Engines and assets

- Psych Engine releases: https://github.com/ShadowMario/FNF-PsychEngine/releases/tag/1.0.4
- Psych Engine Extra Keys releases: https://github.com/FunkinExtraKeys/FNF-PsychEngine-EK/releases/tag/0.4.6
- Kade Engine releases: https://github.com/Kade-github/Kade-Engine/releases/tag/1.8
- Leather Engine releases: https://github.com/Leather128/LeatherEngine/releases
- Codename Engine releases: https://github.com/CodenameCrew/CodenameEngine/releases/tag/v1.1.0-rc4
- Codename Engine ARM64 Linux work (PR): https://github.com/CodenameCrew/CodenameEngine/pull/1245
- Funkin' releases: https://github.com/FunkinCrew/Funkin/releases/tag/v0.8.7
- Funkin' official itch page: https://ninja-muffin24.itch.io/funkin
- FNF asset licence: https://github.com/FunkinCrew/funkin.assets/blob/main/LICENSE.md
- Funkin' code/assets licence file: https://github.com/FunkinCrew/Funkin/blob/main/LICENSE.md
- Batocera Windows/Wine system page: https://wiki.batocera.org/systems:windows
- Batocera unsupported-emulator FAQ (Wine architecture limits): https://wiki.batocera.org/not_supported_emulators

### GameBanana

- API docs: https://api.gamebanana.com/
- `Core/Item/Data`: https://api.gamebanana.com/docs/endpoints/Core/Item/Data
- `Core/List/Section`: https://api.gamebanana.com/docs/endpoints/Core/List/Section
- Add app: https://gamebanana.com/apps/add
- Terms of service: https://gamebanana.com/wikis/334
- FNF game page (ID 8694): https://gamebanana.com/games/8694

### GitHub limits

- Release asset limits: https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases ("under 2 GiB" per file, up to 1,000 assets).
- GitHub-hosted runner specs: https://docs.github.com/en/actions/reference/runners/github-hosted-runners (public standard Linux runner listed as 4 CPU, 16 GB RAM, 14 GB SSD).

### KDE proof of concept

- PoC result and limits: `poc/kde-labwc/RESULT.md`
- PoC scripts and evidence: `poc/kde-labwc/`
- Batocera 44 x86-64-v3 image: https://mirrors.o2switch.fr/batocera/x86-64-v3/stable/last/batocera-zen3-x86-64-v3-44-20261116.img.gz
- Batocera 44 initramfs init script: `package/batocera/boot/batocera-initramfs/init` at commit `a3638a92778e8c4a7d2e69fc329ca77e6c901e90`
- Arch Linux bootstrap: https://geo.mirror.pkgbuild.com/iso/latest/archlinux-bootstrap-x86_64.tar.zst
- Batocera Unofficial Add-Ons KDE Plasma reference: https://batoaddons.app/docs/system-utilities/kde-plasma-desktop

### Free build environments

- GitHub-hosted runners: https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- GitHub Actions billing and included usage: https://docs.github.com/en/billing/concepts/product-billing/github-actions
- GitHub plans / Codespaces allowances: https://docs.github.com/en/get-started/learning-about-github/githubs-plans
- GitHub Codespaces machine types: https://docs.github.com/en/codespaces/about-codespaces/what-are-codespaces
- Oracle Cloud Always Free resources: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- Batocera compile guide: https://wiki.batocera.org/compile_batocera.linux

### Owner-supplied reference

- `docs/reference/boot-sequence/neon-funkstation-boot-sequence.gif`
- `docs/reference/boot-sequence/README.md`

---

## 17. Stage 1 conclusion

The preflight is complete and was approved with six conditions. Those conditions are addressed in `docs/preflight/STAGE-2-REVISION.md`: a minimal KDE Plasma 6.8 + Arch rootfs + labwc proof of concept ran in a local QEMU VM and switched between Gaming Mode and Desktop Mode without a reboot; baseline x86-64 and Raspberry Pi 3 remain first-class roadmap targets; free build environments were investigated without spending money; copyrighted FNF assets and music stay out of redistributable images unless permission exists; and no public GitHub repository is created before the owner confirms the account and permissions. The project is still constrained by full-image build infrastructure, asset rights, ARM64 engine binaries and the remaining KDE integration work. Those constraints are stated above and are not hidden behind the prototype.

**No Stage 2 implementation has started. The revised Stage 2 plan awaits owner approval.**
