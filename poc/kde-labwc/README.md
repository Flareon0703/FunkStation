# FunkStation KDE + Arch rootfs + labwc proof of concept

This folder holds the small technical proof of concept requested by the owner before Stage 2: **KDE Plasma (Arch Linux rootfs) nested inside Batocera 44's labwc session**, with a switch between Gaming Mode and Desktop Mode and no reboot.

**Status:** complete in a local QEMU virtual machine (test runs on 2026-12-22 and 2026-12-23, same VM). See [`RESULT.md`](RESULT.md) for the measured result, evidence, and limits. Verified: Plasma 6.8 nested in labwc as UID 1000, Konsole keyboard input, `/userdata` write as UID 1000, exit back to Gaming Mode, repeated switching (4 entries, 4 exits, twice via F1). Not verified: audio (the VM has no sound card), pointer input, performance on real hardware (TCG timings only). This is **not** the full Desktop Mode implementation. It does not build the full desktop, does not modify the Batocera image, and does not add FunkStation product code.

## Layout

| Path | Purpose |
| --- | --- |
| `RESULT.md` | What was tested, measured results, screenshots, limits and what remains for Stage 8. |
| `build-kde-rootfs.sh` | Builds the minimal Arch Linux rootfs and installs the small KDE package set inside Batocera's `/userdata/funkstation/desktop/rootfs`. Runs as root inside Batocera. |
| `files/fs-desktop-enter.py` | Creates a private mount namespace, mounts devices, `/sys`, `/proc`, `/dev/shm`, `/run` sockets and an ID-mapped `/userdata`, writes the namespace id, then switches root with `pivot_root` and runs the command. |
| `files/fs-desktop-launch.sh` | Starts Plasma as UID 1000 through `fs-desktop-enter.py`, adds a fullscreen rule for KWin's nested window in labwc, waits for Plasma to exit, cleans up the container and restores the mouse cursor. Runs foreground so EmulationStation gets control back when it exits. |
| `files/fs-desktop-exit.sh` | Ends the Plasma session (same effect as logging out) so the launcher returns to Gaming Mode. |
| `evidence/` | Screenshots (1920x1080), a preview and logs from the VM runs: `01` and `03`-`07` PNGs, `desktop.log`, `build.log`, `packages.txt`, `preview-gaming.jpg` (1024x576 preview). |
| `tools/qmp.py` | Small QMP helper used to send keys (`key` sends one key per HMP call; use `cmd "sendkey ctrl-shift-t"` for a chord) and take diagnostics from the VM. |

The enter/exit design follows the Batocera Unofficial Add-ons KDE Plasma add-on (`kdeplasma`, GPL-3): a private mount namespace, `pivot_root`, KWin nested as a fullscreen client of labwc, and the desktop user as UID 1000. The scripts here are a small independent PoC, not a copy of that add-on, and do not include its installer, services, Flatpak integration or hotkey manager.

## How it works

1. Gaming Mode runs Batocera's labwc Wayland compositor and EmulationStation.
2. `fs-desktop-launch.sh` is called in Gaming Mode (in the test, by binding it over `/usr/bin/filemanagerlauncher`, which EmulationStation runs on F1; see `RESULT.md`). It adds a `ToggleFullscreen` window rule for `KDE Wayland Compositor*` to labwc's `rc.xml`, then starts `startplasma-wayland`.
3. `fs-desktop-enter.py` unshares the mount namespace and builds a minimal container view: only the needed `/dev` nodes (GPU, input, sound, tty, uinput, video, hidraw), a fresh devpts and `/dev/shm`, read-only `/sys`, fresh `/proc`, `/run/wayland-0` and audio sockets under `/host-run`, and `/userdata` mapped so the desktop user (UID 1000) sees root-owned files as its own and writes back as root. It then `pivot_root`s into the Arch rootfs and runs `dbus-run-session startplasma-wayland` as user `funkstation` (UID 1000).
4. KWin runs in its nested Wayland backend and is a fullscreen window of labwc. Plasma's session D-Bus is private (`dbus-run-session`). No systemd is used inside the container (`systemdBoot=false`).
5. Logging out of Plasma (or running `fs-desktop-exit.sh`) ends `startplasma-wayland`. The launcher stops processes left in the container's mount namespace, removes the runtime state and returns. The caller (EmulationStation or the shell) shows Gaming Mode again.

## Minimal package set and settings

- Arch bootstrap: `archlinux-bootstrap-x86_64.tar.zst` from `https://geo.mirror.pkgbuild.com/iso/latest/`.
- Packages: `plasma-desktop`, `kwin`, `plasma-workspace`, `breeze`, `konsole`, `mesa`, `ttf-dejavu`.
- User: `funkstation`, UID 1000, groups `video,audio,input`, no password, no sudo.
- No lock screen/dimming/suspend settings; a test Konsole window is started at login through an XDG autostart entry.
- No FNF assets, music or mods are used.

## How to reproduce in a VM

These steps assume a running Batocera 44 x86-64-v3 system (VM or physical) reachable over SSH as root, with enough free `/userdata` space (the minimal rootfs needs roughly 2-3 GB plus package cache).

```sh
# Inside Batocera, as root:
mkdir -p /userdata/funkstation/desktop
# copy build-kde-rootfs.sh and the files/ scripts to /userdata/funkstation/desktop/
chmod +x /userdata/funkstation/desktop/*.sh /userdata/funkstation/desktop/*.py
bash /userdata/funkstation/desktop/build-kde-rootfs.sh

# Start Desktop Mode from a running labwc session:
/userdata/funkstation/desktop/fs-desktop-launch.sh
# The call returns when Plasma exits. To end Plasma from another shell:
/userdata/funkstation/desktop/fs-desktop-exit.sh
```

To launch with **F1** from EmulationStation, bind the launcher over Batocera's F1 file-manager launcher for the current boot:

```sh
mount --bind /userdata/funkstation/desktop/fs-desktop-launch.sh /usr/bin/filemanagerlauncher
```

This bind mount is runtime-only and changes no image files.

To take a screenshot of what labwc shows (including the nested KDE window):

```sh
XDG_RUNTIME_DIR=/run WAYLAND_DISPLAY=wayland-0 grim /tmp/screen.png
```

## VM setup notes

- QEMU 11.2.0 (portable Windows build) with TCG only; 2 vCPU, 3 GB RAM, `-cpu max`.
- GPU: `-device virtio-vga-gl,xres=1280,yres=720 -display egl-headless`. This exposes a virgl render node to the guest and lets Mesa use the host GPU through QEMU, which is required for Batocera's and Arch's GL/EGL paths. The VM uses the host GPU through QEMU's `egl-headless` backend.
- Disk: official Batocera 44 x86-64-v3 image, MD5 checked, resized by 8 GB; Batocera first-boot `autoresize=true` grew `/userdata` to 8.3 GB.
- Serial console on `ttyS0`, SSH via QEMU user networking host forward `127.0.0.1:2222`.
- **Initramfs harness note:** the initrd extracted from the downloaded image failed its gzip CRC check, so the VM was booted with a minimal initramfs rebuilt from Batocera 44's own init script (`package/batocera/boot/batocera-initramfs/init` at commit `a3638a92778e8c4a7d2e69fc329ca77e6c901e90`) and a static BusyBox 1.35.0 binary. The Batocera SquashFS and userland under test were unchanged. This is a test-harness detail, not a product change.

## Limits

This proof of concept demonstrates technical feasibility only. It does not include audio, network/Bluetooth/udisks/UPower services, polkit authorization, a private system D-Bus, browser sandboxing, display settings, offline bundling, signed/pinned packages, SBOM, overlay/update handling, or real hardware testing. Those remain Stage 8 work. See `RESULT.md` for the full list.
