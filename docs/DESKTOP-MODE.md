# Desktop Mode

Desktop Mode runs KDE Plasma 6 (Wayland) on top of Gaming Mode without a
reboot. Mods, engines, saves and settings in `/userdata/funkstation` are shared
because both modes run on the same system in the same mount namespace tree.

## Status in 0.1.0-alpha

| Part | Status |
| --- | --- |
| KDE Plasma 6 + Arch rootfs, nested KWin inside Batocera labwc, F1 switching | **Proof of concept PASSED** in an earlier QEMU VM (`poc/kde-labwc/RESULT.md`): Plasma entered and exited four times with status 0, EmulationStation kept running, keyboard input reached a real Konsole and files appeared in `/userdata`. Not verified there: audio, pointer, hardware. |
| Installer script `funkstation desktop install` | Implemented (`funkstation/scripts/desktop/fs-desktop-install.sh`); **not run end to end in the Alpha VM**. |
| Launcher/exit scripts in the alpha image | Present in `/userdata/funkstation/desktop/`; **not exercised in the Alpha VM** (rootfs not installed). |
| F1 dispatcher mount at boot | **Verified in the Alpha VM** boot log: `F1 dispatcher mounted`. |
| KDE rootfs in the alpha image | **Not included** (about 2.5 GB; build on demand). |
| Desktop Mode entry in Other Games | Created by `funkstation sync` only when the rootfs is present (unit-tested). |

## How it works

1. `funkstation desktop install` runs `fs-desktop-install.sh`:
   - downloads the Arch Linux bootstrap and installs with `pacstrap`:
     `plasma-desktop kwin plasma-workspace breeze breeze-gtk konsole dolphin
     falkon plasma-nm kscreen plasma-pa systemsettings powerdevil kio-extras
     xdg-utils mesa ttf-dejavu`,
   - creates the user `funkstation` (UID 1000) and a desktop link to the mods
     folder,
   - stores everything in `/userdata/funkstation/desktop/rootfs` and prints
     `BUILD_OK` when finished.
2. F1 in EmulationStation calls `/usr/bin/filemanagerlauncher`, which at boot
   was bind-mounted to `funkstation/bin/fs-f1.sh`:
   - if the KDE rootfs is present → `desktop/fs-desktop-launch.sh`,
   - else → `bin/filemanagerlauncher.orig` (Batocera's original file manager).
3. `fs-desktop-launch.sh` starts KDE Plasma as a fullscreen nested KWin window
   inside Batocera's labwc session, as UID 1000, using `fs-desktop-enter.py`
   (mount namespace helper) to share `/run` sockets (Wayland, PipeWire, Pulse)
   with the host session. It logs to `desktop/logs/desktop.log`.
4. Leaving Plasma (desktop button or F1 inside Plasma) runs
   `fs-desktop-exit.sh`; the launcher cleans up processes in the container's
   mount namespace and Gaming Mode (EmulationStation) is visible again.
5. `funkstation sync` adds a **Desktop Mode** entry to *Other Games* while the
   rootfs is present and removes the entry when it is absent.

## Try it (owner machine, expected to work, not verified in the alpha VM)

```
funkstation desktop status        # shows installed / not installed
funkstation desktop install       # needs internet and about 2.5 GB free in /userdata
funkstation sync                  # adds the Desktop Mode port
funkstation desktop launch        # or press F1 in EmulationStation / choose Other Games → Desktop Mode
funkstation desktop exit          # or use the Desktop Mode exit button / F1 inside Plasma
```

Requirements and limits: x86-64-v3, Batocera labwc session running, root
access (Batocera runs as root). Audio and pointer input were not verified in
the proof of concept. Performance on real hardware was not measured.

## Files

- `funkstation/scripts/desktop/fs-desktop-install.sh` — rootfs installer
- `funkstation/scripts/desktop/fs-desktop-launch.sh` — launcher
- `funkstation/scripts/desktop/fs-desktop-exit.sh` — exit helper
- `funkstation/scripts/desktop/fs-desktop-enter.py` — namespace/socket helper
- `funkstation/bin/fs-f1.sh` — F1 dispatcher
- `poc/kde-labwc/` — proof of concept scripts, result and evidence
