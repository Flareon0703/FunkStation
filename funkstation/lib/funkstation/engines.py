"""Engine catalog and adapter manager.

Adapters are data-only JSON manifests in <app>/adapters. Each one records
the engine identity, version, architecture, dependencies, fixed launch
command, supported mod formats, save/config locations, known limitations and
provenance. External engines are installed by the user from their own
downloaded archives; FunkStation does not redistribute third-party engine
builds that contain copyrighted assets.
"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Any

from . import archive, config, util

ENGINE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,47}$")
REQUIRED_ADAPTER_FIELDS = (
    "engine_id",
    "display_name",
    "engine_version",
    "supported_os",
    "supported_arch",
    "support_status",
    "dependencies",
    "launch",
    "mod_formats",
    "detection_signatures",
    "save_locations",
    "config_locations",
    "known_limitations",
    "provenance",
)
ENGINE_LIMITS = {
    "max_files": 20000,
    "max_total": 4 * 1024**3,
    "max_file": 2 * 1024**3,
}
BUILTIN_ENGINE = "funkengine"


class EngineError(ValueError):
    """Raised for invalid engine operations."""


def validate_adapter(data: Any) -> list[str]:
    """Return a list of schema problems for an adapter manifest."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["adapter is not a JSON object"]
    for field in REQUIRED_ADAPTER_FIELDS:
        if field not in data:
            errors.append(f"missing field: {field}")
    if not ENGINE_ID_RE.match(str(data.get("engine_id", ""))):
        errors.append("engine_id must match ^[a-z0-9][a-z0-9-]{1,47}$")
    launch = data.get("launch")
    if not isinstance(launch, dict):
        errors.append("launch must be an object")
    else:
        executable = launch.get("executable")
        if not isinstance(executable, str) or not executable or executable.startswith("/") or ".." in Path(executable).parts:
            errors.append("launch.executable must be a relative path inside the engine tree")
        args = launch.get("args", [])
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            errors.append("launch.args must be a list of strings")
        env = launch.get("env", {})
        if not isinstance(env, dict):
            errors.append("launch.env must be an object")
    for field in ("dependencies", "mod_formats", "detection_signatures", "save_locations", "config_locations", "known_limitations", "supported_os", "supported_arch"):
        if field in data and not isinstance(data[field], list):
            errors.append(f"{field} must be a list")
    if not isinstance(data.get("provenance"), dict):
        errors.append("provenance must be an object")
    return errors


def _adapters_dir() -> Path:
    return config.app_dir() / "adapters"


def load_adapters() -> dict[str, dict[str, Any]]:
    """Load and validate every adapter manifest. Invalid ones are skipped and logged."""
    adapters: dict[str, dict[str, Any]] = {}
    folder = _adapters_dir()
    if not folder.is_dir():
        return adapters
    for path in sorted(folder.glob("*.json")):
        data = util.load_json(path)
        problems = validate_adapter(data)
        if problems:
            util.log_event("engines", f"adapter {path.name} rejected: {'; '.join(problems)}")
            continue
        adapters[data["engine_id"]] = data
    return adapters


def get_adapter(engine_id: str) -> dict[str, Any]:
    adapters = load_adapters()
    if engine_id not in adapters:
        raise EngineError(f"engine adapter not found: {engine_id}")
    return adapters[engine_id]


def _registry_file() -> Path:
    return config.path("settings", "engines.json")


def _load_registry() -> dict[str, Any]:
    data = util.load_json(_registry_file(), {"installed": {}})
    if not isinstance(data, dict) or not isinstance(data.get("installed"), dict):
        data = {"installed": {}}
    return data


def _save_registry(registry: dict[str, Any]) -> None:
    util.save_json(_registry_file(), registry)


def install_info(engine_id: str) -> dict[str, Any] | None:
    """Return install information for an engine, or None if it is not installed."""
    if engine_id == BUILTIN_ENGINE:
        adapter = load_adapters().get(BUILTIN_ENGINE)
        if not adapter:
            return None
        return {
            "engine_id": engine_id,
            "version": adapter["engine_version"],
            "path": "builtin",
            "builtin": True,
            "installed_at": None,
            "status": "installed",
        }
    installed = _load_registry().get("installed", {}).get(engine_id)
    if isinstance(installed, dict):
        check = engine_dir(engine_id, str(installed.get("version", ""))) / str(
            (load_adapters().get(engine_id) or {}).get("launch", {}).get("executable", "")
        )
        installed = dict(installed)
        installed["builtin"] = False
        installed["present"] = check.is_file()
        return installed
    return None


def is_installed(engine_id: str) -> bool:
    info = install_info(engine_id)
    if not info:
        return False
    return bool(info.get("builtin")) or bool(info.get("present", True))


def engine_dir(engine_id: str, version: str | None = None) -> Path:
    """Directory that holds the engine files (built-in engine lives in the app dir)."""
    if engine_id == BUILTIN_ENGINE:
        return config.app_dir()
    if not ENGINE_ID_RE.match(engine_id):
        raise EngineError(f"invalid engine id: {engine_id!r}")
    if version is None:
        info = install_info(engine_id)
        if not info:
            raise EngineError(f"engine is not installed: {engine_id}")
        version = str(info.get("version", ""))
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,31}$", version):
        raise EngineError(f"invalid engine version: {version!r}")
    return config.path("engines", engine_id, version)


def catalog() -> list[dict[str, Any]]:
    """Every adapter with its install state, sorted by display name."""
    adapters = load_adapters()
    installed = _load_registry().get("installed", {})
    rows: list[dict[str, Any]] = []
    for engine_id, adapter in adapters.items():
        info = install_info(engine_id)
        details = {
            "engine_id": engine_id,
            "adapter": adapter,
            "installed": bool(info),
            "install": info,
        }
        if not info and engine_id in installed:
            details["installed"] = bool(is_installed(engine_id))
        rows.append(details)
    return sorted(rows, key=lambda row: str(row["adapter"].get("display_name", "")).lower())


def installed_engines() -> list[dict[str, Any]]:
    """Adapters that are installed and usable on this machine."""
    return [row for row in catalog() if row["installed"]]


def install_engine_archive(
    engine_id: str,
    archive_path: Path | str,
    *,
    replace: bool = False,
) -> dict[str, Any]:
    """Install a user-supplied engine archive for an external adapter.

    The archive is validated with the same rules as mods, extracted into a
    staging area, checked for the declared executable, and moved into the
    engine store. Only the declared executable gets the execute bit.
    """
    if engine_id == BUILTIN_ENGINE:
        raise EngineError("the built-in FunkEngine is part of FunkStation and cannot be replaced from an archive")
    adapter = get_adapter(engine_id)
    if adapter.get("support_status") in ("unsupported", "source-build-required"):
        raise EngineError(
            f"{adapter['display_name']} has no supported Linux binary archive; "
            "see the adapter's known limitations and provenance"
        )
    if "linux" not in [str(v).lower() for v in adapter.get("supported_os", [])]:
        raise EngineError(f"{adapter['display_name']} does not declare Linux support")
    source_path = Path(archive_path)
    if not source_path.is_file():
        raise EngineError(f"archive not found: {source_path}")
    if source_path.suffix.lower() != ".zip":
        raise EngineError("unsupported engine archive format; ZIP is supported")
    version = str(adapter["engine_version"])
    target = engine_dir(engine_id, version)
    if target.exists():
        if not replace:
            raise EngineError(f"{adapter['display_name']} {version} is already installed (use --replace to reinstall)")
        shutil.rmtree(target)
    archive_sha = util.sha256_file(source_path)
    staging = config.path("downloads", "staging", util.new_id("eng-"))
    staging.mkdir(parents=True, exist_ok=True)
    try:
        extracted = staging / "payload"
        archive.safe_extract_zip(source_path, extracted, ENGINE_LIMITS)
        payload_root = archive.strip_single_root(extracted)
        executable = (payload_root / adapter["launch"]["executable"]).resolve()
        try:
            executable.relative_to(payload_root.resolve())
        except ValueError as exc:
            raise EngineError("launch.executable escapes the engine archive") from exc
        if not executable.is_file() or executable.is_symlink():
            raise EngineError(
                f"archive does not contain the expected executable "
                f"'{adapter['launch']['executable']}' for {adapter['display_name']}"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(payload_root), str(target))
        os.chmod(target / adapter["launch"]["executable"], 0o755)
        registry = _load_registry()
        registry["installed"][engine_id] = {
            "version": version,
            "installed_at": util.now_iso(),
            "source": {"archive": archive_sha, "file": source_path.name},
        }
        _save_registry(registry)
        util.log_event("engines", f"installed {engine_id} {version} from {source_path.name} (sha256 {archive_sha[:12]})")
        return install_info(engine_id) or {}
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def uninstall_engine(engine_id: str) -> dict[str, Any]:
    """Remove a user-installed external engine. The built-in engine stays."""
    if engine_id == BUILTIN_ENGINE:
        raise EngineError("the built-in FunkEngine cannot be uninstalled")
    get_adapter(engine_id)
    registry = _load_registry()
    entry = registry["installed"].pop(engine_id, None)
    if not entry:
        raise EngineError(f"engine is not installed: {engine_id}")
    folder = config.path("engines", engine_id).resolve()
    try:
        folder.relative_to(config.path("engines").resolve())
    except ValueError as exc:
        raise EngineError("refusing to remove a path outside the engine store") from exc
    if folder.exists():
        shutil.rmtree(folder)
    _save_registry(registry)
    util.log_event("engines", f"uninstalled {engine_id}")
    return {"engine_id": engine_id, "removed": bool(entry)}


def _engine_for_directory(folder: str) -> str | None:
    """Find an adapter whose launch executable exists under folder."""
    for adapter in load_adapters().values():
        executable = adapter.get("launch", {}).get("executable", "")
        if executable and (Path(folder) / executable).is_file():
            return str(adapter["engine_id"])
    return None


def describe_engine(adapter: dict[str, Any], info: dict[str, Any] | None) -> str:
    """Human-readable multi-line description used by the CLI and the frontend."""
    status = "Installed" if info else "Not installed"
    lines = [
        f"{adapter['display_name']} {adapter['engine_version']}",
        f"Status: {status} ({adapter.get('support_status', 'unknown')})",
        f"Architectures: {', '.join(adapter.get('supported_arch', []))}",
        f"Mod formats: {', '.join(adapter.get('mod_formats', []))}",
        f"Save locations: {', '.join(adapter.get('save_locations', []))}",
        f"Config locations: {', '.join(adapter.get('config_locations', []))}",
    ]
    for limitation in adapter.get("known_limitations", []):
        lines.append(f"Limit: {limitation}")
    return "\n".join(lines)
