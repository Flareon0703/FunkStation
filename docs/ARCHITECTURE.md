# Architecture

```
Boot
  └─ Batocera 44 (x86-64-v3 image)
       ├─ /userdata/system/custom.sh ──► /userdata/funkstation/bin/fs-boot.sh
       │     ├─ bind-mount bin/fs-f1.sh over /usr/bin/filemanagerlauncher (F1)
       │     ├─ first-run (once) or sync
       │     ├─ request EmulationStation restart if the system list changed
       │     └─ music start (mpv daemon, quiet failure)
       └─ labwc (Wayland) ──► EmulationStation (theme set "funkstation")
             ├─ System view: six systems from es_systems_custom.cfg
             │     FNF Mods · FNF Engines · Recently Played · Favourites ·
             │     Collections · Other Games (Batocera ports)
             ├─ Game view: gamelist entries with cover, metadata, description
             └─ Launch: /userdata/funkstation/bin/funkstation es-play|es-engine <token>
                   └─ launcher.launch_mod(mod_id)
                         └─ engine executable (FunkEngine = bin/fs-engine)
                               └─ python3 -m funkengine.main
```

## Modules (`funkstation/lib/funkstation/`)

| Module | Role |
| --- | --- |
| `config.py` | Paths and environment overrides (`FUNKSTATION_ROOT`, `FUNKSTATION_APP`, `FUNKSTATION_ROMS`, `FUNKSTATION_ES_CONFIG`, `FUNKSTATION_THEMES`, `FUNKSTATION_SPLASH`), layout creation, version. |
| `util.py` | JSON files with atomic replace, ids, slugs, SHA-256, human sizes, log lines. |
| `archive.py` | Safe ZIP inspection/extraction and folder copy, single-root stripping, file listing. |
| `library.py` | Mod records, import pipeline, detection, cover install, verify/repair, favourites, collections, versions, uninstall, launch history, built-in seeding. |
| `engines.py` | Adapter validation/loading, install registry, external engine archive install/uninstall, catalog. |
| `launcher.py` | Build engine arguments and environment, run engine, record result, ES token entry points (`es_play`, `es_engine`). |
| `frontend.py` | EmulationStation `es_systems_custom.cfg`, `es_settings.cfg` merge, tokens and gamelists, recent/favourites/collections views, desktop port, theme rendering, ES restart. |
| `themes.py` | Theme validation, built-in/user theme discovery, apply, import. |
| `music.py` | Music library, playlists, presets, queue building, mpv daemon and client, suspend/resume. |
| `gamebanana.py` | Public API client (subfeed, search, profile page, download), HTML to text. |
| `maintenance.py` | Backup/restore/recover/selfcheck/diagnostics. |
| `desktop.py` | Desktop Mode status, install/launch/exit wrappers, F1 dispatcher check. |
| `cli.py` | `funkstation` command line groups and handlers. |

## FunkEngine (`funkstation/lib/funkengine/main.py`)

- `load_pack` / `load_chart` — validated FunkPack loading (paths must stay
  inside the mod folder; notes sorted; 4 columns).
- `judge_offset` — SICK/GOOD/OK/BAD windows; `rank_for` — D..S+.
- `Game` — display (fullscreen scaled 1280x720), audio (music + synthesised
  hit/miss blips), song select, gameplay, results, best-score JSON per
  mod/song in the save dir, event loop.
- `fs-engine --mod <dir> --home <dir> --save-dir <dir> [--song ID] [--windowed]`.

## Data roots and generated files

```
/userdata/funkstation/          persistent data + application (app root = data root in the image)
  bin/ lib/ adapters/ themes/ assets/ builtin-mods/ builtin-music/ splash/ scripts/ vendor/
  app-manifest.json             SHA-256 of app files (selfcheck)
  mods/ saves/ artwork/ collections/ music/ downloads/ settings/ logs/ desktop/ screenshots/ backups/
/userdata/system/configs/emulationstation/es_systems_custom.cfg   six systems
/userdata/system/configs/emulationstation/es_settings.cfg        merged settings
/userdata/roms/{fnfmods,fnfengines,funkrecent,funkfavourites,funkcollections}/   tokens + gamelist.xml
/userdata/roms/ports/                                            Other Games (+ Desktop Mode.sh when KDE is installed)
/userdata/themes/funkstation/                                    rendered ES theme
/userdata/splash/{splash.mp4,boot-logo.png}                      boot splash files
```

## Design choices

- **Overlay, not a fork.** Batocera keeps its own kernel, drivers, EmulationStation
  and update mechanism. FunkStation only writes user data and generated config.
- **Generated frontend data.** EmulationStation is never patched. Everything in
  its config is derived from the library and can be regenerated with
  `funkstation sync`.
- **Honest compatibility.** Import only sets "untested"; "launched" needs a
  real exit code 0 from the engine.
- **Data-only adapters and themes.** They are validated JSON, never executed.
- **No copyrighted content.** Only original assets and permissive third-party
  runtime files are shipped.
