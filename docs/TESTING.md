# Testing

## Unit tests (no VM needed)

```
python -m unittest discover -s tests -v
```

- 35 tests in `tests/test_funkstation.py`, standard library `unittest`.
- Every test uses a temporary data root (`FUNKSTATION_ROOT`, `FUNKSTATION_ROMS`,
  `FUNKSTATION_ES_CONFIG`, `FUNKSTATION_THEMES`, `FUNKSTATION_SPLASH`) and never
  touches a real installation.
- pygame-ce is required for `FunkEngineTests`; the tests set
  `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy`. On the Windows host the
  host pygame package is used (Python 3.12); on the FunkStation image the
  bundled vendor runtime is used (Python 3.14).
- On Windows without Administrator rights one symlink test is skipped.
- Runtime on the Windows host is about 2 minutes (slow disk/antivirus);
  on Linux it is much faster.

What the suite covers: archive safety, mod import/detection/versions/verify/
repair/uninstall, seeding, favourites, collections, engine adapters and archive
install, EnulationStation system XML, tokens, gamelists, recent ordering, ES
favourite merge, Desktop Mode port toggle, theme validation/apply/import,
music library/playlists, GameBanana mapping and download refusal, backup/
restore/recover/selfcheck/diagnostics, FunkEngine pack/chart/judgement/headless
playthrough, CLI end to end via subprocess.

## Manifest and syntax checks

```
python -m py_compile funkstation/lib/funkstation/*.py funkstation/lib/funkengine/*.py tools/*.py
python tools/make_manifest.py
bash -n tools/vm-deploy.sh funkstation/bin/fs-boot.sh funkstation/bin/fs-f1.sh
```

`funkstation selfcheck` on a machine compares every app file (except
`vendor/`) against `app-manifest.json` and verifies each mod payload.

## VM test (the Alpha test)

1. Boot a Batocera 44 x86-64-v3 QEMU VM (see `tools/vm-deploy.sh` and
   `BUILDING.md`). The Alpha used QEMU TCG with 2 vCPUs, 3 GB RAM,
   `virtio-vga-gl` + `egl-headless`, and virtio HDA audio captured to a WAV.
2. Deploy: `bash tools/vm-deploy.sh` (packs, copies, installs, runs first-run,
   restarts EmulationStation).
3. Check the boot hook log: `/userdata/funkstation/logs/boot.log`.
4. Drive EmulationStation with QEMU `sendkey` (see `poc/kde-labwc/tools/qmp.py`)
   and capture screens with
   `XDG_RUNTIME_DIR=/run WAYLAND_DISPLAY=wayland-0 grim /tmp/fs-shot.png`.
5. Then: FNF Engines → FunkEngine 0.1.0 → Neon Pulse → Enter → play → wait for
   results → Esc to return.
6. Verify on the guest:

   ```
   tail /userdata/funkstation/logs/launch.log
   funkstation mods info neon-pulse
   ls /userdata/funkstation/saves/neon-pulse/scores/ /userdata/roms/funkrecent/
   funkstation selfcheck
   ```

7. Power off cleanly (`poweroff`) and convert the disk image.

### Tips and pitfalls found in the Alpha test

- Under TCG, EmulationStation takes minutes to load the theme after a restart;
  wait for the screen to stop being black before sending keys.
- EmulationStation shows systems in alphabetical order. Batocera adds its own
  collection systems unless `CollectionSystemsAuto` and
  `CollectionSystemsCustom` are empty; FunkStation now writes both keys.
- Do not share a `<group>` across the FunkStation systems: Batocera merges
  grouped systems into one carousel entry.
- The ES theme logo for a system comes from
  `/userdata/themes/funkstation/<system>/theme.xml`; the folder name must match
  the `<theme>` value in the system entry.
- Under load, SSH banner exchange can time out; use long timeouts (60–150 s)
  and one command per connection.
- The QEMU WAV audio capture has a placeholder RIFF size header; parse the PCM
  after the `data` chunk instead of using Python's `wave` module.

## What was not tested

See `TEST-REPORT.md` section 2.7 and `KNOWN-ISSUES.md`: physical hardware,
external engines, live GameBanana, menu music daemon, boot video, Desktop Mode
in the Alpha VM, controllers, baseline x86-64, ARM64/Pi 3, BIOS/UEFI boot of
the release image.
