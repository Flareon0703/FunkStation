"""Small helpers shared by the FunkStation modules."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import tempfile
import uuid
from pathlib import Path
from typing import Any

from . import config


def now_iso() -> str:
    """UTC timestamp in ISO 8601 form (seconds precision)."""
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def load_json(path: Path | str, default: Any = None) -> Any:
    """Read a JSON file. Return default when the file is missing or invalid."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return default
    except (OSError, ValueError):
        return default


def save_json(path: Path | str, value: Any) -> None:
    """Write JSON atomically (temp file + rename), creating parent directories."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2, sort_keys=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target)
    finally:
        try:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
        except OSError:
            pass


def new_id(prefix: str = "") -> str:
    """Short random identifier."""
    token = uuid.uuid4().hex[:12]
    return f"{prefix}{token}" if prefix else token


def slugify(text: str, fallback: str = "item") -> str:
    """Lowercase ASCII slug suitable for file names and identifiers."""
    ascii_text = text.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return (slug or fallback)[:48].strip("-") or fallback


def sha256_file(path: Path | str, chunk: int = 1024 * 1024) -> str:
    """SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def human_size(num: int) -> str:
    value = float(num)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return f"{num} B"


def log_event(scope: str, message: str) -> None:
    """Append one line to logs/funkstation.log. Never raises."""
    try:
        log_dir = config.path("logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        line = f"{stamp} [{scope}] {message}\n"
        with open(log_dir / "funkstation.log", "a", encoding="utf-8") as handle:
            handle.write(line)
    except OSError:
        pass
