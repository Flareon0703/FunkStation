# Roadmap

Priorities follow the project brief. Status in brackets refers to
0.1.0-alpha (see `PROJECT-STATUS.md`).

## Done in 0.1.0-alpha

- Build scripts, original assets, manifest, deploy script.
- Bootable Batocera 44 x86-64-v3 image with FunkStation overlay.
- Firmware boot of the release qcow2 in QEMU through BIOS (SeaBIOS) and UEFI
  (OVMF).
- Gaming Mode carousel with six systems and the FunkStation theme.
- FunkEngine with a bundled original demo mod; launch from EmulationStation;
  gameplay, results, best score, save/return flow.
- Mod library (import, metadata, versions, verify, repair, uninstall,
  favourites, collections), engine adapters, themes, menu music library,
  GameBanana client, backups/recover/selfcheck, CLI.
- Desktop Mode proof of concept (earlier VM) and installer/launcher scripts.

## Next: 0.2.0-alpha (hardware and engines)

1. **Physical hardware test** on an x86-64-v3 PC: GPU, HDMI audio, gamepad,
   TV, real hardware BIOS/UEFI boot, performance.
2. **Controllers**: test EmulationStation gamepad input; add gamepad support to
   FunkEngine (buttons for the four lanes, Start, Back).
3. **External engines**: collect official Linux archives, test install and
   launch for Psych Engine, Psych Engine EK, Kade Engine, Leather Engine,
   Codename Engine; update adapter status with evidence. Decide on V-Slice.
4. **Desktop Mode**: run `funkstation desktop install` end to end on a test
   machine, test F1 switching, audio/pointer sharing, and the Other Games port.
5. **Boot splash**: verify `splash.mp4` and startup art playback; add theme
   sound hooks.
6. **Live GameBanana test**: validate browse/search/info/download against the
   real API, handle rate limits and HTML changes.

## Later

7. **Baseline x86-64** build (Batocera x86-64 non-v3 image) and test.
8. **Raspberry Pi 3**: Gaming Mode roadmap item. Needs a Batocera ARM image,
   Python/pygame for ARM, and real hardware performance testing before any
   claim. FNF engines on Pi 3 are unverified.
9. **Updates**: signed update package for the app folder; Batocera base
   update procedure; image recovery.
10. **More demo content**: original FunkPack songs with hold notes, more
    themes, collections shipped by default.
11. **Polish**: theme description clipping, theme picker in the frontend,
    on-screen messages for engines without a demo, results layout check in VM.

## Non-goals

- Bundling copyrighted FNF assets, music, charts or engine builds.
- Paid services or telemetry.
- Modifying Batocera's kernel, drivers or EmulationStation binary.
