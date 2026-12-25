# Installing FunkStation Alpha v0.1.0-alpha

There are two ways to install: use the release image (recommended for a quick
look) or add FunkStation to an existing Batocera 44 x86-64-v3 installation.

**Tested only in QEMU.** Read [KNOWN-ISSUES.md](KNOWN-ISSUES.md) first. Keep a
backup of any disk you write.

## Option A — release image (QEMU)

Release assets:

| File | Purpose |
| --- | --- |
| `funkstation-alpha-v0.1.0.qcow2.part-aa`, `.part-ab`, `.part-ac` | Compressed qcow2 image (18.5 GiB virtual disk), split below 2 GiB per part |
| `SHA256SUMS` | SHA-256 of the joined qcow2, of each part and of the source archive |
| `SOURCE-funkstation-v0.1.0-alpha.tar.gz` | Copy of the `funkstation/` application folder with the bundled pygame-ce runtime (also includes the wheel and pygame's tests/docs; the image copy leaves those out) |

1. Download all parts into one folder.
2. Join and check:

   ```
   cat funkstation-alpha-v0.1.0.qcow2.part-* > funkstation-alpha-v0.1.0.qcow2
   sha256sum -c SHA256SUMS
   ```

3. Boot the qcow2 in QEMU (20 GB virtual disk, 3 GB RAM, 2 CPUs or more):

   ```
   qemu-system-x86_64 -machine q35 -accel kvm -cpu host -smp 2 -m 3072 \
     -drive file=funkstation-alpha-v0.1.0.qcow2,if=virtio,format=qcow2 \
     -device virtio-vga-gl -display gtk,gl=on
   ```

   Without KVM (for example on Windows), use `-accel tcg,thread=multi -cpu max`.
   Expect a **slow first boot** under TCG (8–20 minutes to EmulationStation in
   the Alpha checks); KVM is much faster. The display backend must support
   OpenGL: if QEMU says the display does not have OpenGL support, add `,gl=on`
   to `-display` (or use `-display egl-headless` for a run without a window).
   A plain `virtio-vga` (no GL) shows the boot splash, but the Wayland
   compositor exits without an EGL renderer and EmulationStation does not
   start. QEMU VNC cannot show the `virtio-vga-gl` screen.

4. Boot: the release image already has a prepared `/userdata` with FunkStation
   installed, so Batocera does not need to expand or prepare it. At each boot
   the hook `fs-boot.sh` runs `funkstation sync` (it runs `first-run` only when
   `settings/theme.json` is missing, for example on a fresh manual install).
   EmulationStation starts with the FunkStation theme.

5. Play the demo: **FNF Engines → FunkEngine 0.1.0 → Neon Pulse → Enter**.
   In gameplay press **D F J K** or the **arrow keys**; **Esc** stops the song
   and **Esc** again returns to Gaming Mode.

### Notes on the image

- **Firmware boot tested (2026-12-24):** the release qcow2 boots through
  normal BIOS (SeaBIOS, q35, virtio disk) and UEFI (OVMF 4 MB pflash code +
  `OVMF_VARS_4M.fd` template) firmware in QEMU. Both reached EmulationStation
  with the FunkStation theme; `funkstation selfcheck` passed and the guest
  powered off cleanly. UEFI needs a matched OVMF code file and a fresh copy of
  `OVMF_VARS_4M.fd` (540,672 bytes) as the writable vars file. Under TCG the
  first boot takes 8–20 minutes to EmulationStation. See `BUILD-REPORT.md` section 2,
  `evidence/vm-logs/release-qcow2-bios-boot-check.txt`,
  `evidence/vm-logs/release-qcow2-uefi-boot-check.txt` and
  `tools/vm-boot-qcow2-firmware.sh`. Physical hardware was not tested.
- The earlier test VM and release-image check used QEMU `-kernel`/`-initrd`
  from the image files (`boot/vmlinuz`, `initrd-poc.gz`). If firmware boot does
  not start on your machine, that method still works:
  `-kernel boot/vmlinuz -initrd initrd-poc.gz -append "label=BATOCERA console=tty3"`.
- To write the image to a physical disk, convert it to raw first:
  `qemu-img convert -O raw funkstation-alpha-v0.1.0.qcow2 funkstation.raw`
  (about 20 GB), then write `funkstation.raw` to a spare disk of 20 GB or more.
  **Not tested on physical hardware.**
- Root SSH (if enabled in Batocera) is `root` / `linux`.

## Option B — add FunkStation to Batocera 44 x86-64-v3

Use the official Batocera 44 x86-64-v3 image (baseline x86-64 is not supported
by this alpha) and follow "Manual install on a running Batocera 44 machine" in
[BUILDING.md](BUILDING.md). In short:

1. Copy the `funkstation/` folder to `/userdata/funkstation`.
2. Make the scripts executable and copy the desktop scripts, the default music
   track and the splash files.
3. Save `/usr/bin/filemanagerlauncher` as
   `/userdata/funkstation/bin/filemanagerlauncher.orig`.
4. Create `/userdata/system/custom.sh` that calls
   `/userdata/funkstation/bin/fs-boot.sh`.
5. Run `/userdata/funkstation/bin/funkstation first-run` and restart
   EmulationStation.

`fs-boot.sh` is safe to run at every boot: it runs `sync` after first-run,
mounts the F1 dispatcher and starts the menu music daemon when available.

## Option C — Desktop Mode (optional, not in the image)

Desktop Mode needs an Arch Linux rootfs with KDE Plasma (about 2.5 GB) in
`/userdata/funkstation/desktop/rootfs`:

```
funkstation desktop install
```

The installer builds the rootfs from Arch mirrors with `pacstrap`. It needs
internet access and free space on `/userdata`. **It was not run end to end in
the Alpha VM** — the Desktop Mode proof of concept was verified earlier with
the same scripts (`poc/kde-labwc/RESULT.md`). When the rootfs is present,
`funkstation sync` adds **Desktop Mode** to *Other Games*, and F1 in
EmulationStation starts KDE Plasma, which shares `/userdata` with Gaming Mode.
Press the Desktop Mode exit button on the desktop or F1 inside Plasma to return.

## First run and everyday use

| Action | How |
| --- | --- |
| Change theme | `funkstation themes apply sunset-pink` (or `electric-cyan`), then restart EmulationStation |
| Import a mod ZIP | `funkstation mods import /userdata/Downloads/mymod.zip` |
| Browse GameBanana | `funkstation gamebanana browse` (needs internet; not tested live) |
| Install an engine | `funkstation engines install psych-engine /userdata/Downloads/PsychEngine-Linux.zip` |
| Toggle favourite | Select a mod in FNF Mods and press the Favourite button in EmulationStation (two-way sync on the next `sync`) |
| Backups | `funkstation backup create --full`, `funkstation backup list`, `funkstation backup restore <name>` |
| Check integrity | `funkstation selfcheck` |
| Repair state | `funkstation recover` |
| Diagnostics | `funkstation doctor --save /userdata/funkstation/logs/doctor.txt` |
