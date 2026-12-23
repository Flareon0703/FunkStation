# Mods and the FunkPack format

## Where mods live

```
/userdata/funkstation/
  mods/<mod_id>/
    mod.json                      record (metadata, versions, hashes, source)
    versions/<vN>/payload/...     extracted mod files
  mods/<mod_id>/versions/<vN>/    (v1, v2, ... are created in order)
  artwork/<mod_id>/cover.png      cover art (png, jpg or webp)
  saves/<mod_id>/                 per-mod saves, HOME and engine files
  downloads/sources/<sha256>.zip  cached source archive for repair
  settings/library.json           index rebuilt from mod records
  collections/<collection_id>.json
```

## Importing a mod

```
funkstation mods import /path/to/mod.zip
funkstation mods import /path/to/folder --name "My Mod" --creator "Me" --version 1.2
funkstation mods import /path/to/new.zip --update <mod_id>     # add a new version
```

Rules (`archive.py`):

- ZIP or folder only. 7z and other formats are refused with a clear message.
- No path traversal, absolute paths, drive letters, backslashes, NUL or control
  characters, symbolic links or special files.
- Limits: 20,000 files, 4 GiB total, 2 GiB per file, 500:1 compression ratio,
  240-character paths, no encrypted entries, no duplicate names.
- Every file is written with mode 0644. Nothing in a mod is ever executed
  directly by the importer.
- A single wrapper folder is removed (`MyMod-1.0/data/...` → `data/...`), except
  top-level `data/` and `assets/`, which are part of mod formats.
- The source ZIP is cached under `downloads/sources/` so **Repair** can restore
  a damaged payload later.

After import the library detects the format and engine:

| Content | Format | Engine | Compatibility shown |
| --- | --- | --- | --- |
| `pack.json` with `"format": "funkpack"` | `funkpack` | `funkengine` | Untested (not launched yet) |
| `data/config/modpack.ini` | `codename-engine` | `codename-engine` | Untested |
| Any `data/` folder | `psych-engine` | `psych-engine` | Untested |
| Anything else | `unknown` | `unknown` | Unknown engine (cannot launch) |

Detection is a hint. A mod only becomes **Compatible (launched successfully)**
after a launch with exit code 0 (`record_launch`), and the detail text says
"launch exit 0; full gameplay not verified".

## FunkPack (FunkEngine format)

`pack.json` at the payload root:

```json
{
  "format": "funkpack",
  "format_version": 1,
  "id": "neon-pulse",
  "name": "Neon Pulse",
  "creator": "FunkStation Originals",
  "version": "1.0.0",
  "engine_version": "0.1.0",
  "description": "Short description.",
  "cover": "cover.png",
  "songs": [
    {
      "id": "neon-pulse",
      "title": "Neon Pulse",
      "artist": "FunkStation Originals",
      "bpm": 120,
      "audio": "audio/neon-pulse.wav",
      "chart": "charts/neon-pulse-normal.json",
      "duration_ms": 36000
    }
  ]
}
```

- Every path (`audio`, `chart`, `cover`) must stay inside the mod folder.
- Audio: WAV, OGG or MP3 that pygame-ce can load (the bundled demo uses WAV).
- Chart file: `{"notes": [{"time": 3000, "column": 0, "length": 0}, ...]}`
  - `time` in milliseconds from the start of the audio,
  - `column` 0–3 (D/F/J/K or Left/Down/Up/Right),
  - `length` reserved (0 = tap note; hold notes are not implemented yet).
- Charts must be sorted by `time`. Notes are judged at the first press within
  ±170 ms: SICK ±45, GOOD ±90, OK ±135, BAD ±170. Misses pass the window.

Build a pack by copying `funkstation/builtin-mods/neon-pulse` and editing
`pack.json`, charts, audio and cover. All assets you ship must be your own or
clearly licensed.

## Library management

| Task | Command |
| --- | --- |
| List / filter | `funkstation mods list [--engine X] [--favourites] [--collection C] [--search TEXT]` |
| Details | `funkstation mods info <id>` |
| Edit metadata / cover | `funkstation mods edit <id> --name N --description D --creator C --cover file.png` |
| Favourite | `funkstation mods favourite <id> [--off]` |
| Versions | `funkstation versions <id> [--select v1]` |
| Verify | `funkstation mods verify <id>` |
| Repair | `funkstation mods repair <id>` |
| Uninstall | `funkstation mods uninstall <id> [--purge-saves]` |
| Collections | `funkstation collections create|add|remove|delete|list|show` |
| Launch | `funkstation mods launch <id> [--version v1] [--song ID]` |

- **Uninstall keeps saves** unless `--purge-saves` is given.
- **Verify** compares SHA-256 hashes of the active payload. **Repair** restores
  it from the cached ZIP or the built-in source folder.
- Built-in mods are seeded once (`settings/seeded.json`); after uninstall they
  are not re-added automatically.

## EmulationStation view

`funkstation sync` (run at boot and after changes) writes:

- `/userdata/roms/fnfmods/<mod_id>.funkmod` token + `gamelist.xml`
- `/userdata/roms/funkrecent/<mod_id>.funkrecent` (newest first, max 12)
- `/userdata/roms/funkfavourites/<mod_id>.funkfavourite`
- `/userdata/roms/funkcollections/<collection_id>__<mod_id>.funkcollection`

Each gamelist entry shows name, description with **Creator / Version /
Installed version / Engine / Format / Compatibility / Last played /
Favourite**, cover art, play count, last played date and sort name.
EmulationStation favourite toggles are merged back into the library on the next
sync (`settings/es-sync.json` remembers what was last written).
