#!/usr/bin/env python3
"""Write funkstation/app-manifest.json (SHA-256 of every app file except vendor/)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "funkstation"
SKIP_PARTS = {"vendor", "__pycache__", ".git", "logs", "settings", "music", "mods", "saves", "downloads"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    files: dict[str, str] = {}
    for path in sorted(APP.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(APP).as_posix()
        parts = rel.split("/")
        if any(part in SKIP_PARTS for part in parts[:-1]):
            continue
        if parts[0] == "vendor" or rel == "app-manifest.json" or rel.endswith(".pyc"):
            continue
        files[rel] = sha256(path)
    manifest = {
        "format": 1,
        "version": "0.1.0-alpha",
        "created": sys.argv[1] if len(sys.argv) > 1 else "2026-12-23",
        "note": "Vendor runtime (vendor/site-packages) is excluded and checked separately by selfcheck.",
        "files": files,
    }
    (APP / "app-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"manifest written: {len(files)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
