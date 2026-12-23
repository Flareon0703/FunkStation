# FunkStation PoC result — KDE Plasma + Arch rootfs + labwc

**Test runs:** 2026-12-22 (setup and first Plasma launches) and 2026-12-23 (final verified session), same local QEMU virtual machine and same `/userdata`.
**Verdict:** the basic mechanism works on x86-64-v3 in this VM. Real KDE Plasma 6.8 starts nested inside Batocera 44's labwc session as UID 1000, a real KDE application (Konsole) accepts keyboard input and writes to `/userdata`, and the screen returns to Gaming Mode without a reboot, repeatedly. This is a minimal technical proof of concept, **not** the full Desktop Mode product. Audio and pointer input were **not** verified.

---

## 1. Test environment

| Item | Value |
| --- | --- |
| Host | Existing Windows laptop, no administrator rights |
| VM | Portable QEMU 11.2.0, TCG software CPU emulation (no KVM/WHPX), `-accel tcg,thread=multi,tb-size=512`, `-cpu max`, 2 vCPU, 3 GB RAM |
| GPU | `-device virtio-vga-gl,xres=1280,yres=720 -display egl-headless` (host GPU through virgl) |
| Guest | Official Batocera 44 "Malachite" x86-64-v3 (`zen3`) image, `20261116`, MD5 checked |
| Storage | `/userdata` 8.3 GB after Batocera `autoresize=true`; 2.6 GB used after the rootfs build, 5.3 GB free |
| Control | QMP on `127.0.0.1:4444`, SSH as root on `127.0.0.1:2222`, serial log |
| Screenshots | `grim` on Batocera's labwc socket (`XDG_RUNTIME_DIR=/run WAYLAND_DISPLAY=wayland-0`) |
| Input | QEMU HMP `sendkey` (one key or `a-b` chord per call) |

**Harness note:** the initrd inside the downloaded Batocera image failed its gzip CRC check, so the VM booted with a minimal initramfs rebuilt from Batocera 44's own init script (`package/batocera/boot/batocera-initramfs/init` at commit `a3638a92778e8c4a7d2e69fc329ca77e6c901e90`) and a static BusyBox 1.35.0. The Batocera SquashFS and userland under test were not changed. This is a test-harness workaround only.

## 2. What was built

- **Rootfs:** minimal Arch Linux inside `/userdata/funkstation/desktop/rootfs`, built by `build-kde-rootfs.sh`: Arch bootstrap plus 555 packages, 2.4 GB on disk (`evidence/packages.txt`).
  Key versions: `plasma-desktop 6.8.4-1`, `kwin 6.8.4-3`, `plasma-workspace 6.8.4-1`, `breeze 6.8.4-1`, `konsole 26.12.0-1`, `mesa 1:26.3.3-1`, `ttf-dejavu 2.37+18+g9b5d1b2f-8`.
- **Desktop user:** `funkstation`, UID/GID 1000, groups `video,input,audio`, no password, no sudo.
- **Session:** `fs-desktop-enter.py` creates a private mount namespace (fresh `/dev` with standard nodes, devpts, `/dev/shm`, read-only `/sys`, fresh `/proc`, `/host-run` with the labwc Wayland socket and Batocera's PipeWire/Pulse sockets, ID-mapped `/userdata`), then `pivot_root`s into the Arch rootfs and runs `dbus-run-session startplasma-wayland` as UID 1000. `fs-desktop-launch.sh` adds the labwc fullscreen rule for `KDE Wayland Compositor*` at launch, waits for Plasma to exit, kills leftover processes in the namespace and returns. `fs-desktop-exit.sh` ends the session (`pkill startplasma-wayland`).
- **Autostart:** one Konsole window at login (`~/.config/autostart/fs-konsole.desktop`) so a real KDE application is on screen.
- No FNF assets, music or mods are involved.

## 3. Tests and results

| # | Test | Expected | Actual | Verdict |
| --- | --- | --- | --- | --- |
| 1 | Gaming Mode boot | Batocera boots to labwc + EmulationStation | ES shown (screenshot `01`, taken 2026-12-22); ES PID 3700 stayed alive for all entries and exits | **Pass** |
| 2 | Rootfs build (`build-kde-rootfs.sh`) | Rootfs installed, `BUILD_OK` printed | Packages, user, configs and autostart were installed. The closing `du -sh` walked the bind-mounted `/proc` and returned an error, so `set -e` stopped the script before `BUILD_OK` (see `evidence/build.log`). **Fixed in the repo afterwards** (the `du` call now excludes `proc`, `sys` and `dev` and its exit status is ignored); the fixed command was run by hand and reports 2.4G. The VM was not rebuilt. | **Pass, script fixed** |
| 3 | Desktop Mode launch (shell) | Plasma starts as a fullscreen nested KWin window | Plasma desktop, bottom panel and Konsole window at 1920x1080 (`03`). Done twice: 09:58:59 and 10:46:26 (CET) | **Pass** |
| 4 | Real KDE application | A KDE app launches and is interactive | Konsole 26.12.0 with Breeze decoration at a bash prompt (`03`, `04`) | **Pass** |
| 5 | Rendering | KWin composites the desktop | KWin `supportInformation` over D-Bus: KWin 6.8.4, Qt 6.12.1, Operation Mode `Wayland`, output backend `KWin::Wayland::WaylandBackend`, screen `WL-0` 1920x1080 scale 1, compositing active OpenGL ES, renderer `virgl (ANGLE (Intel, Intel(R) HD Graphics 520 ...))`, Mesa 26.3.3, focus policy ClickToFocus (read live over D-Bus from `org.kde.KWin /KWin supportInformation`; transcript not saved to a file before shutdown). Wallpaper, panel, clock, task manager and tray are drawn (`03`, `06`, `07`) | **Pass** |
| 6 | Keyboard input to KDE | Typed keys reach the KDE app | Keys sent through QEMU reach the kernel (`/dev/input/event1`), labwc, KWin and Konsole. In Konsole: `ls` printed the Arch root, `id` printed `uid=1000(funkstation) gid=1000(funkstation) groups=1000(funkstation),983(video),992(input),995(audio)`, and a `touch` command ran (`04`). KDE shortcuts also work: Meta+D (Show Desktop), Meta+F9 (Present Windows, listing only `~ : bash — Konsole`), Ctrl+Shift+T (Konsole new tab, new shell process observed), Ctrl+Shift+F (Konsole find bar) | **Pass** |
| 7 | Filesystem access as UID 1000 | Desktop user can write `/userdata` | `touch /userdata/funkstation/desktop/konsole-write-test` typed in Konsole created the file, confirmed from SSH on the host; `/` inside the container is the Arch rootfs (`bin boot dev etc home host-run lib ... userdata var`) | **Pass** |
| 8 | Audio | Output through Batocera's audio server | **Not tested.** The VM has no emulated sound card (no `-audiodev` or sound device in the QEMU command line). Batocera's PipeWire/Pulse sockets exist on the guest (`/run/pipewire-0`, `/run/pulse/native`, PipeWire processes running) and the launcher wires them into the container as `/host-run/pipewire-0` and `/host-run/pulse/native` with `PIPEWIRE_REMOTE` and `PULSE_SERVER`, but no sound can be played in this VM. The sockets and PipeWire processes were checked live over SSH; not saved as a separate file | **Not verified** |
| 9 | Pointer / mouse | Click and move in KDE | **Not verified.** QEMU HMP relative mouse moves were not reliable in this setup and no click interaction was confirmed. All interaction tests used the keyboard (focus policy is ClickToFocus) | **Not verified** |
| 10 | Exit Desktop Mode | Plasma exits, Gaming Mode returns, ES keeps running | Done 4 times with `fs-desktop-exit.sh`: `startplasma-wayland exited (0)` at 10:45:48, 11:08:07, 11:16:24, 11:20:33; `desktop launcher done` each time; ES PID 3700 unchanged; screen back to EmulationStation (`05`) | **Pass** |
| 11 | F1 switch from Gaming Mode | F1 opens Desktop Mode instead of the file manager | `mount --bind /userdata/funkstation/desktop/fs-desktop-launch.sh /usr/bin/filemanagerlauncher` (runtime only; original is Batocera's pcmanfm launcher) then QEMU `sendkey f1`. Launcher started at 11:11:58 and 11:17:41; desktop drawn both times (`06`, `07`) | **Pass with quirk** (see 5.1) |
| 12 | Repeated switching | Several round trips, no reboot | 4 entries (2 shell, 2 F1) and 4 exits in one boot, no reboot, ES never restarted | **Pass** |
| 13 | Logs | Captured | `evidence/desktop.log` (stdout/stderr of launcher, startplasma, KWin, plasmashell and Konsole, with markers `== ... desktop launch requested`, `== ... startplasma-wayland exited (0)`, `== ... desktop launcher done`), `evidence/build.log`, `evidence/packages.txt` | **Pass** |
| 14 | Performance | Measured, honest | See section 4. TCG times only; not representative of real hardware | **Measured, not representative** |

## 4. Switching timeline (CET, one boot)

| Session | Entry | Requested | `startplasma-wayland` + KWin running | Desktop fully drawn | Exit requested → exited (0) | Launcher done |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | shell (`fs-desktop-launch.sh`) | 09:58:59 | ≈ +30 s | first run: wallpaper + panel after ≈ 4 min (Konsole on black after ≈ 2 min) | 10:45:45 → 10:45:48 | 10:46:06 |
| 2 | shell | 10:46:26 | 10:46:54 | 10:50:51 (4 min 25 s; Konsole on black 10:48:30, panel + wallpaper 10:50:17) | ≈ 11:07:40 → 11:08:07 | 11:08:49 |
| 3 | **F1** in ES | 11:11:58 | ≈ 11:12:20 | by 11:15:52 (≤ 3 min 54 s) | ≈ 11:16:00 → 11:16:24 | 11:16:42 |
| 4 | **F1** in ES | 11:17:41 | ≈ 11:18:00 | by 11:20:00 (≈ 2 min 19 s) | ≈ 11:20:10 → 11:20:33 | 11:20:55 |

Observations:

- Under pure TCG, Plasma needs minutes to paint. The first run looked like a "black screen" for minutes; it was only slow painting. KWin's window appears on black first, then Konsole, then the panel and wallpaper.
- Exit is much faster than start even under TCG: from the exit request, `startplasma-wayland` exited with status 0 after 3, 27, 24 and 23 s in the four sessions, and the launcher finished 18, 42, 18 and 22 s after that. EmulationStation then repainted within tens of seconds: in the last cycle a capture 30 s after the exit was still blank and one 20 s later was complete; in the first F1 cycle the ES screen was complete by 11:17:22.
- These timings say nothing about real hardware. KWin compositing is OpenGL ES on the host GPU through virgl, but the CPU is fully emulated.

## 5. Known issues, quirks and noise

1. **First F1 press after the first exit was not registered.** After the bind mount, the first `sendkey f1` produced no launcher entry. An arrow key in EmulationStation visibly changed the screen, and the next F1 started Desktop Mode. The second F1 cycle started with a single F1 press. Cause not investigated; possibly keyboard focus in labwc right after the nested KWin window closed. Stage 8 must test the real ES menu action, not a bind mount.
2. **KDE clock shows UTC.** The panel showed 10:15 while the guest clock was 11:15 CET. The launcher uses `env -i` and sets no timezone; the BUA reference links `/etc/localtime`. Cosmetic; Stage 8 item.
3. **`build-kde-rootfs.sh` `du` error.** See test 2. Fixed in the repo after the VM run.
4. **Keyboard test false alarm, fixed in `tools/qmp.py`.** Early attempts sent `sendkey l s ret` as one HMP command; HMP rejected it (`invalid char 's' in expression`) and sent nothing. `qmp.py key` now sends one key per call and fails loudly on an HMP error. Keyboard delivery was never broken.
5. **Non-fatal log noise** (full text in `evidence/desktop.log`): `org.freedesktop.systemd1` activation failure (no systemd in the container, by design, `systemdBoot=false`), polkit assertions from `libddcutil`, KSplash exit status 1 on exit, portal/at-spi messages, xkbcomp warnings, a `error: XDG_RUNTIME_DIR is invalid or not set` + `Wayland connection failed` pair at launcher start and end (origin not traced; no visible effect), labwc `client () did not respond to configure request in 100 ms` when KWin starts.
6. **QEMU/serial noise:** `virtio_gpu_virgl_process_cmd: ctrl 0x103, error 0x1203` (SET_SCANOUT invalid parameters) recurs about every 60 s from boot. It did not prevent compositing or screenshots; probably a virgl/scaling detail of this VM setup.
7. **No `kglobalacceld`** runs in the container. KWin's own shortcuts and application shortcuts worked without it; Plasma global shortcuts that need the daemon were not tested.
8. **Minimal environment:** no polkit agent, no portals of use, no audio client tools, no systemd. Expected for this PoC.
9. **`/usr/bin/filemanagerlauncher` bind mount** was runtime-only; it was removed on a best-effort basis before the VM was shut down. No image file was changed. The test also created `/userdata/funkstation/desktop/konsole-write-test`, removed during cleanup.
10. The PoC rootfs was built from the network at test time. It is not the offline, signed, pinned bundle planned for Stage 8.

## 6. What this does not prove

- No audio playback, no pointer/mouse interaction, no network, Bluetooth, UPower, udisks2, polkit, private system D-Bus, browser sandbox, display-mode control, suspend or shutdown.
- No baseline x86-64, no Raspberry Pi, no physical GPU, no controller, no real hardware performance.
- No real FNF engine or mod; no FNF assets or music.
- Not the full desktop: Plasma, KWin, Breeze, Konsole, Mesa and a font only. No Dolphin, browser, System Settings, panel layout, ES suspend/resume integration, or in-ES Desktop Mode entry.
- One VM, one run, one screenshot tool (`grim` on labwc's output).

## 7. Stage 8 follow-ups (from this run)

- Real ES integration for entering Desktop Mode (no bind mount), and the `S31emulationstation suspend`/resume flow.
- Pointer input test with an absolute-capable input path.
- Audio: VM with an emulated sound card and QEMU WAV capture; check Plasma volume and a player through Batocera's PipeWire/Pulse socket.
- Timezone/locale wiring in the launcher.
- Decide how errors from optional steps are handled in the launcher and build script (the `du` case).
- Recheck the first-F1-press focus quirk with the real ES menu action.
- Performance and memory measurements on KVM or real hardware (this run's timings are TCG-only).

## 8. Recommendation

The Stage 1 design (Arch rootfs, private mount namespace with `pivot_root`, KWin nested in labwc, UID 1000 desktop) is proven feasible on x86-64-v3 for launch, rendering, keyboard input, `/userdata` access, exit and repeated switching in one VM. Proceed with the revised Stage 2 plan as written in `docs/preflight/STAGE-2-REVISION.md`; Desktop Mode productization stays Stage 8 with the follow-ups above.

## 9. Evidence files

| File | Content |
| --- | --- |
| `evidence/01-gaming-mode.png` | Gaming Mode (EmulationStation) before any Desktop Mode entry |
| `evidence/03-desktop-plasma.png` | Plasma desktop: wallpaper, panel, Konsole, 1920x1080 |
| `evidence/04-konsole-keyboard-filesystem.png` | Konsole after `ls`, `id` and `touch .../konsole-write-test` typed via QEMU keys |
| `evidence/05-return-to-gaming.png` | EmulationStation back on screen after `fs-desktop-exit.sh` |
| `evidence/06-desktop-entered-via-f1.png` | Desktop Mode entered by F1 (first F1 cycle) |
| `evidence/07-desktop-second-f1-cycle.png` | Desktop Mode entered by F1 (second F1 cycle) |
| `evidence/desktop.log` | Launcher + Plasma/KWin/Konsole output with all run markers (4 entries, 4 exits on 2026-12-23). It also holds two earlier entries from PoC setup on 2026-12-22: an exit status 127 from an early launcher test, and an entry at 23:48:40 with no exit line (the VM was restarted after a host outage during setup). |
| `evidence/build.log` | Rootfs build log (includes the `du` error before the fix) |
| `evidence/packages.txt` | `pacman -Q` of the rootfs (555 packages) |
| `evidence/preview-gaming.jpg` | Small preview (1024x576) of the Gaming Mode screenshot |

Screenshots are taken with `grim` at 1920x1080 from labwc's output, so they show exactly what the nested KWin window puts on screen.
