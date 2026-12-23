# Contributing to FunkStation

Thanks for helping. FunkStation is an alpha and takes contributions by small,
tested steps.

## Ground rules

1. **No copyrighted FNF content.** Do not add official Friday Night Funkin'
   music, sprites, charts, characters, engine binaries that bundle them, or
   ripped assets. Use original or clearly licensed assets and say where they
   come from.
2. **£0 rule.** Do not add paid services, paid dependencies or telemetry.
3. **Be honest in documentation.** If you did not test it, write "not tested".
   Say whether it ran in a VM or on hardware.
4. **No third-party engine binaries in the repository.** Engines are installed
   by the user from their own archive.
5. **Themes are data.** Themes never contain scripts or executables and never
   supply launch commands.

## Code style

- Python 3.12+ standard library only in `funkstation/lib/funkstation`; the only
  bundled third-party runtime is pygame-ce (for FunkEngine).
- Keep modules small and focused. Use `config.path()` for data paths, never
  hard-coded `/userdata/...` paths inside library code.
- Shell scripts: `#!/bin/bash` or `#!/bin/sh`, `set -eu`, quote variables, log
  to `/userdata/funkstation/logs/`.
- No new files outside the layout unless they are documented.

## Development flow

```
python -m unittest discover -s tests -v        # 35 tests, all must pass
python tools/make_manifest.py                  # after changing app files
python -m py_compile funkstation/lib/funkstation/*.py funkstation/lib/funkengine/*.py
```

If you change behavior, add or update a test in `tests/test_funkstation.py`.
If you change the frontend, test it in a VM and attach a screenshot to the pull
request. If you change the theme template, attach before/after screenshots of
the carousel and the game list.

## Commit messages

Short first line in the imperative mood ("Add ...", "Fix ..."), then a short
paragraph saying why. One topic per commit.

## Pull requests

Use the pull request template. List what you tested, where (VM or hardware),
and what you did not test. Pull requests that add copyrighted content or
untested claims will be sent back.

## Licence

By contributing you agree that your contribution is released under the MIT
Licence in [LICENSE](LICENSE).
