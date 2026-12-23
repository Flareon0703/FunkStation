# Engine adapters

FunkStation keeps engine knowledge in **data-only JSON manifests** in
`funkstation/adapters/`. An adapter records identity, platform, fixed launch
command, accepted mod formats, save/config locations, limitations and
provenance. Adapters cannot run anything until the user installs an engine
from their own archive.

## Adapters in Alpha v0.1.0-alpha

| Engine ID | Display name | Version | Status | Mod formats | Launch executable | Installed in image |
| --- | --- | --- | --- | --- | --- | --- |
| `funkengine` | FunkEngine | 0.1.0 | Bundled and verified (x86-64 VM, 2026-12-23) | `funkpack` | `bin/fs-engine` | Yes (built in) |
| `psych-engine` | Psych Engine | 1.0.4 | Adapter only – not verified | `psych-engine` | `PsychEngine` | No |
| `psych-engine-ek` | Psych Engine EK | 0.4.6 | Adapter only – not verified | `psych-engine` | `PsychEngine` | No |
| `kade-engine` | Kade Engine | 1.8 | Adapter only – not verified | `psych-engine` | `KadeEngine` | No |
| `leather-engine` | Leather Engine | 0.4.2 | Adapter only – not verified | `psych-engine` | `LeatherEngine` | No |
| `codename-engine` | Codename Engine | rc4 | Adapter only – not verified | `codename-engine` | `CodenameEngine` | No |
| `v-slice` | V-Slice (FNF 0.3+) | 0.3.x | Research only – no verified Linux mod loader | (none) | `Funkin` | No |

The Launch command column shows the expected binary; check
`funkstation engines info <id>` for arguments, dependencies and limitations.

## Installing an external engine

No third-party engine binaries are bundled — several distributions include
copyrighted FNF assets. Get an official Linux build yourself, then:

```
funkstation engines install <engine_id> /path/to/engine.zip
funkstation engines list
funkstation engines info <engine_id>
funkstation engines demo --mod-id <mod_id>      # launch a mod on its engine
```

The install check:

1. The engine must declare Linux support and must not be "research only".
2. The ZIP goes through the same safety checks as mods.
3. The archive must contain the declared executable (`launch.executable`) at
   the payload root (after removing a single wrapper folder). Only that file
   gets the execute bit.
4. Files are stored in `/userdata/funkstation/engines/<engine_id>/<version>/`
   and registered in `settings/engines.json`.
5. `funkstation engines uninstall <engine_id>` removes the registry entry and
   the engine folder. FunkEngine cannot be uninstalled.

## Launching a mod

`launcher.launch_mod(mod_id)`:

- Finds the active version payload.
- Checks that the engine adapter exists, the engine is installed, and the mod
  format is accepted by the adapter.
- Runs the engine executable with the adapter's arguments
  (`{mod_dir}`, `{mod_id}`, `{mod_name}`, `{home}`, `{save_dir}`, `{app_dir}`,
  `{engine_dir}`, `{song}`, `{data_root}`) and optional `optional_song_args`
  when a song is given.
- Sets an isolated `HOME`, XDG folders and `TMPDIR` under
  `/userdata/funkstation/saves/<mod_id>/`, plus `FUNKSTATION_MOD_ID`,
  `FUNKSTATION_SAVE_DIR`.
- Suspends menu music, records the exit code (`record_launch`), resumes menu
  music and returns the engine's exit code.

EmulationStation entries call `funkstation es-play <token>` for mod entries and
`funkstation es-engine <token>` for FNF Engines entries. Engine entries with a
`demo.mod_id` (only FunkEngine in this alpha) start that mod. Other entries log
"no demo mod" and return.

## Testing an external engine (not done in this alpha)

Recommended steps before trusting any external engine:

1. Install the engine archive you built or downloaded from its official source.
2. Import a legally obtained test mod for that engine.
3. Run `funkstation mods launch <mod_id>` in a VM and read
   `/userdata/funkstation/logs/launch.log`.
4. Only after a successful launch, update the adapter `support_status` text
   in `tools/write_adapters.py` and the table above.
