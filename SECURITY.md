# Security

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.0-alpha | Yes (alpha, best effort) |

## Reporting a problem

Open a private GitHub security advisory on the repository
(`Security → Report a vulnerability`) or contact the maintainer through GitHub
(`Flareon0703`). Please do not open a public issue for a security problem.
Include the version, what you did, and what happened. Do not attach
copyrighted game files.

## Design notes

FunkStation handles untrusted files (mod ZIPs, engine ZIPs, theme folders,
backups) and runs engines. Its defences:

- **Archive import** (`archive.py`): rejects absolute paths, backslashes, NUL
  and control characters, `..` segments, symbolic links, special files,
  encrypted entries, unsupported compression, oversized entries (limits: 20000
  files, 4 GiB total, 2 GiB per file, 500:1 ratio, 240-character paths), and
  duplicate names. Files are written with mode 0644; nothing is executed.
- **Engine install**: the archive must contain the executable declared in the
  adapter at the expected path. Only that file gets the execute bit. Adapters
  cannot point outside the engine folder.
- **Launch**: the engine path and the optional mod link are checked to stay
  inside the engine folder. Each mod runs with its own `HOME`, XDG folders and
  `TMPDIR` under `/userdata/funkstation/saves/<mod_id>/`.
- **Themes**: data only. `theme.json` is validated (palette colours, layout,
  transition, asset types and sizes). Scripts and executables are rejected.
  The EmulationStation `theme.xml` is generated from FunkStation's own
  template; theme values never become XML.
- **GameBanana**: requests go to `gamebanana.com` only; downloads must start
  with `https://gamebanana.com/`; files are saved under
  `/userdata/funkstation/downloads/`, MD5 from the API is checked when present,
  and nothing is executed.
- **Backups**: member names are checked before extraction.
- **Startup**: `fs-boot.sh` never deletes user data; the F1 dispatcher falls
  back to the original Batocera file manager if Desktop Mode is not installed.

## Known limits

- Engines installed by the user are executed as root inside Batocera (the
  normal Batocera model). Install engines only from sources you trust.
- EmulationStation runs as root in Batocera; a malicious mod payload is not
  sandboxed beyond its `HOME` and working directory.
- The default Batocera root password (`linux`) should be changed on a real
  installation. SSH is disabled by default in Batocera unless you enable it.
- This alpha was not penetration-tested by an external party.
