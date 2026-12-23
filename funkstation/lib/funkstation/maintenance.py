"""Backup, configuration recovery, integrity checks and diagnostics."""
from __future__ import annotations

import datetime as _dt
import os
import shutil
import tarfile
import tempfile
from pathlib import Path
from typing import Any

from . import config, engines, library, music, util


def _backup_dir() -> Path:
    return config.path("backups")


def _safe_members(tar: tarfile.TarFile) -> list[tarfile.TarInfo]:
    members: list[tarfile.TarInfo] = []
    for member in tar.getmembers():
        name = member.name.replace("\\", "/")
        if name.startswith("/") or ".." in Path(name).parts or not (member.isfile() or member.isdir()):
            raise ValueError(f"unsafe backup member: {member.name}")
        members.append(member)
    return members


def create_backup(*, full: bool = False) -> dict[str, Any]:
    """Create a tar.gz backup of configuration and metadata.

    Default: settings, collections, per-mod records, music library metadata.
    With full=True: also artwork, saves, music files and mod payload
    records (never engines). Live data is not changed.
    """
    ensure = config.ensure_layout()
    del ensure
    folder = _backup_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    name = f"funkstation-backup-{stamp}{'-full' if full else ''}.tar.gz"
    target = folder / name
    tmp = folder / f".{name}.tmp"
    include: list[tuple[Path, str]] = []
    for pattern in ("settings/*.json", "collections/*.json", "mods/*/mod.json"):
        for item in sorted(config.data_root().glob(pattern)):
            if item.is_file() and not item.is_symlink():
                include.append((item, item.relative_to(config.data_root()).as_posix()))
    music_lib = music.music_dir() / "library.json"
    if music_lib.is_file():
        include.append((music_lib, "music/library.json"))
    if full:
        for pattern in ("artwork/*/*", "saves/*/*", "music/library/*", "music/presets/*"):
            for item in sorted(config.data_root().glob(pattern)):
                if item.is_file() and not item.is_symlink():
                    include.append((item, item.relative_to(config.data_root()).as_posix()))
    try:
        with tarfile.open(tmp, "w:gz") as tar:
            for path, arcname in include:
                tar.add(path, arcname=arcname, recursive=False)
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            tmp.unlink()
    util.log_event("maintenance", f"backup created: {name} ({len(include)} files)")
    return {"name": name, "path": str(target), "files": len(include), "full": full, "bytes": target.stat().st_size}


def list_backups() -> list[dict[str, Any]]:
    folder = _backup_dir()
    if not folder.is_dir():
        return []
    rows = []
    for item in sorted(folder.glob("*.tar.gz"), reverse=True):
        rows.append({"name": item.name, "bytes": item.stat().st_size, "modified": util.now_iso() if False else _dt.datetime.fromtimestamp(item.stat().st_mtime, _dt.timezone.utc).isoformat()})
    return rows


def restore_backup(name: str) -> dict[str, Any]:
    """Restore configuration files from a backup. Payloads, engines and saves are kept."""
    if "/" in name or "\\" in name or ".." in name:
        raise ValueError("invalid backup name")
    folder = _backup_dir()
    archive = folder / name
    if not archive.is_file():
        raise ValueError(f"backup not found: {name}")
    pre = create_backup()
    restored = 0
    temp_dir = Path(tempfile.mkdtemp(prefix="fs-restore-"))
    try:
        with tarfile.open(archive, "r:gz") as tar:
            _safe_members(tar)
            try:
                tar.extractall(temp_dir, filter="data")
            except TypeError:
                tar.extractall(temp_dir)
        allowed_prefixes = ("settings/", "collections/", "mods/", "music/")
        for source in temp_dir.rglob("*"):
            if not source.is_file():
                continue
            rel = source.relative_to(temp_dir).as_posix()
            if not rel.startswith(allowed_prefixes):
                continue
            if rel.startswith("music/") and rel.count("/") > 1:
                # Only metadata is restored here; audio files are not overwritten.
                continue
            if rel.startswith("saves/") or rel.startswith("artwork/"):
                continue
            target = config.data_root() / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            os.chmod(target, 0o644)
            restored += 1
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    library.rebuild_index()
    result = recover()
    util.log_event("maintenance", f"restored {restored} files from {name}; pre-restore backup {pre['name']}")
    return {"restored_files": restored, "backup": name, "pre_restore_backup": pre["name"], "recover": result}


def recover() -> dict[str, Any]:
    """Repair configuration state without deleting user data.

    Rebuilds the library index from mod records, recreates the layout,
    re-applies the theme and frontend files, re-registers music defaults, and
    reports any missing files. It never removes mods, saves or engines.
    """
    config.ensure_layout()
    report: dict[str, Any] = {"actions": [], "warnings": []}
    library_state = library.rebuild_index()
    report["actions"].append(f"library index rebuilt from records ({len(library_state['mods'])} mods)")
    for mod_id, record in library_state["mods"].items():
        try:
            check = library.verify_mod(mod_id)
            if not check["ok"]:
                report["warnings"].append(
                    f"{mod_id}: {len(check['missing'])} missing, {len(check['modified'])} modified, {len(check['extra'])} extra files (run: funkstation mods repair {mod_id})"
                )
        except Exception as exc:
            report["warnings"].append(f"{mod_id}: verification failed: {exc}")
    music.ensure_defaults()
    report["actions"].append("music library defaults checked")
    try:
        from . import frontend, themes

        active = themes.active_theme()
        try:
            themes.apply_theme(active)
            report["actions"].append(f"theme re-applied: {active}")
        except Exception as exc:
            themes.apply_theme("funkstation-neon")
            report["actions"].append(f"theme {active} failed ({exc}); default theme applied")
        frontend.sync_all()
        report["actions"].append("EmulationStation configuration and gamelists regenerated")
    except Exception as exc:
        report["warnings"].append(f"frontend recovery failed: {exc}")
    report["ok"] = not report["warnings"]
    return report


def selfcheck() -> dict[str, Any]:
    """Verify FunkStation application files against the build manifest and verify mods."""
    manifest_file = config.app_dir() / "app-manifest.json"
    report: dict[str, Any] = {"ok": True, "checked": 0, "missing": [], "modified": [], "mods": [], "warnings": []}
    manifest = util.load_json(manifest_file)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict):
        report["ok"] = False
        report["warnings"].append("app-manifest.json is missing or invalid")
    else:
        for rel, expected in sorted(manifest["files"].items()):
            if rel.startswith("vendor/"):
                continue
            path = config.app_dir() / rel
            report["checked"] += 1
            if not path.is_file():
                report["missing"].append(rel)
                continue
            if util.sha256_file(path) != expected:
                report["modified"].append(rel)
        if report["missing"] or report["modified"]:
            report["ok"] = False
    for record in library.list_mods():
        mod_id = record["id"]
        try:
            check = library.verify_mod(mod_id)
            report["mods"].append({"id": mod_id, "ok": check["ok"], "missing": len(check["missing"]), "modified": len(check["modified"]), "extra": len(check["extra"])})
            if not check["ok"]:
                report["warnings"].append(f"mod {mod_id} needs repair")
        except Exception as exc:
            report["mods"].append({"id": mod_id, "ok": False, "error": str(exc)})
            report["warnings"].append(f"mod {mod_id}: {exc}")
    report["adapters"] = len(engines.load_adapters())
    return report


def diagnostics_text() -> str:
    """Plain-text diagnostics report for users and issue reports."""
    lines: list[str] = []
    lines.append("FunkStation diagnostics")
    lines.append(f"Version: {config.VERSION}")
    lines.append(f"Time (UTC): {util.now_iso()}")
    lines.append(f"Data root: {config.data_root()}")
    lines.append(f"App dir: {config.app_dir()}")
    try:
        usage = shutil.disk_usage(config.data_root())
        lines.append(
            f"Data disk: {util.human_size(usage.used)} used, {util.human_size(usage.free)} free of {util.human_size(usage.total)}"
        )
    except OSError as exc:
        lines.append(f"Data disk: unavailable ({exc})")
    adapters = engines.load_adapters()
    lines.append(f"Engine adapters: {len(adapters)} ({', '.join(sorted(adapters))})")
    lines.append(f"Installed engines: {', '.join(row['engine_id'] for row in engines.installed_engines()) or 'none'}")
    lines.append(f"Mods installed: {len(library.list_mods())}")
    for record in library.list_mods():
        lines.append(
            f"  - {record['id']}: {record['name']} [{record.get('engine')} {record.get('engine_version', '')}] compatibility={record.get('compatibility')}"
        )
    lines.append(f"Collections: {len(library.list_collections())}")
    try:
        lines.append("Music: " + music.format_status(music.status()).replace("\n", " | "))
    except Exception as exc:
        lines.append(f"Music: unavailable ({exc})")
    from . import desktop

    lines.append(f"Desktop Mode: {desktop.status_text()}")
    try:
        from . import themes

        lines.append(f"Theme: {themes.active_theme()}")
    except Exception as exc:
        lines.append(f"Theme: unavailable ({exc})")
    logs = config.path("logs")
    for name in ("launch.log", "funkstation.log", "music.log", "desktop.log"):
        path = logs / name
        if path.is_file():
            tail = path.read_text(encoding="utf-8", errors="replace").splitlines()[-5:]
            if tail:
                lines.append(f"--- last lines of logs/{name} ---")
                lines.extend(tail)
    return "\n".join(lines) + "\n"
