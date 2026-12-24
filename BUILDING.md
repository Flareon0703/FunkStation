# Building FunkStation

FunkStation does not rebuild Batocera. It is an **overlay**: the official
Batocera 44 x86-64-v3 image + the `funkstation/` application folder in
`/userdata/funkstation` + a boot hook in `/userdata/system/custom.sh`.
This keeps the build fast and free, and leaves Batocera's own updates and
configuration intact.

## Requirements

- Windows, Linux or macOS with Python 3.12+ and `bash`, `tar`, `ssh`/`scp`.
- For the assets and boot video: `Pillow` and `imageio-ffmpeg` (only when you
  regenerate assets; the generated files are in the repository).
- For the VM test: QEMU (the Alpha used portable QEMU 11.2.0 on Windows) and
  the official Batocera 44 x86-64-v3 image.
- No paid tools or services.

## 1. Application folder (`funkstation/`)

```
funkstation/
  bin/            funkstation, fs-engine, fs-f1.sh, fs-boot.sh
  lib/funkstation/  app modules (config, archive, library, engines, launcher,
                  frontend, themes, music, gamebanana, maintenance, desktop, cli)
  lib/funkengine/   FunkEngine rhythm engine
  adapters/       7 engine adapter manifests (JSON, data only)
  themes/         3 built-in themes (theme.json + art)
  assets/         backgrounds, system logos, covers, fonts (DejaVu)
  builtin-mods/   neon-pulse (original demo mod, FunkPack)
  builtin-music/  neon-circuit.wav, neon-pulse.wav (original music)
  splash/         splash.mp4, boot-logo.png (original)
  scripts/desktop/  KDE Desktop Mode install/launch/exit scripts
  vendor/         pygame-ce cp314 wheel + extracted site-packages (x86-64 Linux)
  app-manifest.json  SHA-256 of every app file (except vendor/)
```

`funkstation/vendor/` (42 MB) is not in the repository. To get it, unpack
`SOURCE-funkstation-v0.1.0-alpha.tar.gz` from the release, or rebuild it:

```
pip install pygame-ce==2.5.8    # host tests only (Python 3.12 on Windows)
# for the image (x86-64 Linux, Python 3.14):
pip download pygame-ce==2.5.8 --only-binary=:all: --no-deps \
  --platform manylinux2014_x86_64 --python-version 3.14 --implementation cp --abi cp314 \
  -d funkstation/vendor
unzip -q funkstation/vendor/pygame_ce-2.5.8-*.whl -d funkstation/vendor/site-packages
```

`tools/vm-deploy.sh` leaves out the wheel and `pygame/tests` and `pygame/docs`
when it copies the folder to the VM.

Regenerate the generated parts when you change their sources:

```
python tools/write_adapters.py                 # adapters/*.json
python tools/build_assets.py --fonts-dir <dejavu ttf folder>   # art, themes, mod, music, video
python tools/make_manifest.py                  # app-manifest.json
```

`tools/build_assets.py` flags: `--skip-images`, `--skip-audio`,
`--skip-video`, `--force`. All output is original (drawn with Pillow or
synthesised as WAV and H.264).

## 2. Tests

```
python -m unittest discover -s tests -v
```

35 tests. On Windows one test is skipped (symlink rejection needs
Administrator). On the Linux guest all tests run.

## 3. Deploy to a test VM

`tools/vm-deploy.sh` packs `funkstation/` (without the wheel file and
`__pycache__`), copies it to the VM, installs the desktop scripts, copies the
default music track and splash files, saves `/usr/bin/filemanagerlauncher` as
`bin/filemanagerlauncher.orig`, writes `/userdata/system/custom.sh`, runs
`funkstation first-run` and restarts EmulationStation. It expects the VM SSH
port forwarded to `127.0.0.1:2222` (root) and helper scripts in `/tmp/fs-build`
(`vmssh.sh`, `vmscp.sh`).

Manual install on a running Batocera 44 machine:

```
scp -r funkstation root@<batocera-ip>:/userdata/
ssh root@<batocera-ip>
chmod +x /userdata/funkstation/bin/*.sh /userdata/funkstation/bin/funkstation /userdata/funkstation/bin/fs-engine
cp /userdata/funkstation/scripts/desktop/* /userdata/funkstation/desktop/ 2>/dev/null || true
mkdir -p /userdata/funkstation/desktop && cp /userdata/funkstation/scripts/desktop/* /userdata/funkstation/desktop/
cp /userdata/funkstation/builtin-music/neon-circuit.wav /userdata/funkstation/music/library/
mkdir -p /userdata/splash && cp /userdata/funkstation/splash/* /userdata/splash/
cp /usr/bin/filemanagerlauncher /userdata/funkstation/bin/filemanagerlauncher.orig
printf '#!/bin/bash\n/userdata/funkstation/bin/fs-boot.sh\n' > /userdata/system/custom.sh
chmod +x /userdata/system/custom.sh
/userdata/funkstation/bin/funkstation first-run
/usr/bin/batocera-es-swissknife --restart
```

## 4. Release image

The Alpha image is the Batocera 44 x86-64-v3 disk after the VM test and a clean
poweroff, converted to a compressed qcow2 and split into parts below 2 GiB:

```
qemu-img convert -c -O qcow2 batocera-zen3.img funkstation-alpha-v0.1.0.qcow2
split -b 1800M funkstation-alpha-v0.1.0.qcow2 funkstation-alpha-v0.1.0.qcow2.part-
{ sha256sum funkstation-alpha-v0.1.0.qcow2; sha256sum funkstation-alpha-v0.1.0.qcow2.part-*; } > SHA256SUMS
```

See `BUILD-REPORT.md` for the exact sizes and checksums of the alpha build.

What the image contains that the repository does not:

- Batocera 44 itself (from the official image).
- `/userdata/funkstation/` matching `app-manifest.json`.
- Generated frontend files in `/userdata/system/configs/emulationstation/`,
  `/userdata/roms/{fnfmods,fnfengines,funkrecent,funkfavourites,funkcollections}/`,
  `/userdata/themes/funkstation/`.
- The demo run's saved score, Recently Played entry and logs.
- `/userdata/system/custom.sh` calling `fs-boot.sh`.

The KDE Plasma rootfs is **not** in the image.
