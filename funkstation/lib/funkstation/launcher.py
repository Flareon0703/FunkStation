"""Launch a mod on its engine with per-mod saves and menu-music hand-off."""
from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path
from typing import Any

from . import config, engines, library, util


class LaunchError(RuntimeError):
    """Raised when a mod cannot be launched. The message is shown to the user."""


def _log(message: str) -> None:
    util.log_event("launch", message)
    try:
        log_dir = config.path("logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        import datetime as _dt
        stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(log_dir / "launch.log", "a", encoding="utf-8") as handle:
            handle.write(f"{stamp} {message}\n")
    except OSError:
        pass


def _substitute(text: str, values: dict[str, str]) -> str:
    result = text
    for key, value in values.items():
        result = result.replace("{" + key + "}", value)
    return result


def _build_args(template_args: list[str], values: dict[str, str], optional_args: list[str] | None = None) -> list[str]:
    args: list[str] = []
    for item in template_args:
        rendered = _substitute(item, values)
        if "{" in rendered and "}" in rendered:
            # An unfilled placeholder (for example {song}) drops the argument.
            if item.startswith("{") and item.endswith("}") and rendered == item:
                continue
            raise LaunchError(f"unfilled placeholder in engine arguments: {item}")
        args.append(rendered)
    for item in optional_args or []:
        rendered = _substitute(item, values)
        if "{" in rendered and "}" in rendered:
            if item.startswith("{") and item.endswith("}"):
                continue
            raise LaunchError(f"unfilled placeholder in optional engine arguments: {item}")
        args.append(rendered)
    return args


def _ensure_save_dirs(mod_id: str) -> tuple[Path, Path]:
    save_dir = config.path("saves", mod_id)
    home = save_dir / "home"
    for sub in ("home/.config", "home/.local/share", "home/.local/state", "home/.cache", "home/.local/bin", "tmp"):
        (save_dir / sub).mkdir(parents=True, exist_ok=True)
    return save_dir, home


def launch_mod(
    mod_id: str,
    *,
    version_id: str | None = None,
    song: str | None = None,
) -> int:
    """Run the mod and return the engine's exit code. Raises LaunchError."""
    try:
        record = library.get_mod(mod_id)
    except library.LibraryError as exc:
        raise LaunchError(str(exc)) from exc
    version_id = version_id or str(record.get("active_version") or "")
    version = next((v for v in record.get("versions", []) if v.get("id") == version_id), None)
    if not version:
        raise LaunchError(f"{record['name']} has no installed payload")
    mod_dir = config.path("mods", mod_id, "versions", version_id, "payload")
    if not mod_dir.is_dir():
        raise LaunchError(f"payload folder is missing for {record['name']} ({version_id}); run repair")

    engine_id = str(record.get("engine") or "unknown")
    try:
        adapter = engines.get_adapter(engine_id)
    except engines.EngineError as exc:
        raise LaunchError(
            f"Engine '{engine_id}' has no adapter. Import a mod for an installed engine, "
            "or see 'funkstation engines adapters'."
        ) from exc
    if not engines.is_installed(engine_id):
        raise LaunchError(
            f"{adapter['display_name']} {adapter['engine_version']} is not installed. "
            f"Install it from your own official engine archive with: "
            f"funkstation engines install {engine_id} <archive.zip>"
        )
    formats = [str(f).lower() for f in adapter.get("mod_formats", [])]
    mod_format = str(version.get("format") or "unknown").lower()
    if mod_format not in formats:
        raise LaunchError(
            f"{record['name']} uses format '{mod_format}', but {adapter['display_name']} "
            f"accepts {', '.join(formats) or 'no known format'}. It cannot be launched on this engine."
        )
    engine_base = engines.engine_dir(engine_id)
    launch = adapter.get("launch", {})
    exe_rel = str(launch.get("executable", ""))
    exe_path = (engine_base / exe_rel).resolve()
    try:
        exe_path.relative_to(engine_base.resolve())
    except ValueError as exc:
        raise LaunchError("engine executable path escapes the engine folder") from exc
    if not exe_path.is_file():
        raise LaunchError(
            f"engine executable is missing for {adapter['display_name']}: {exe_rel}. "
            "Reinstall the engine."
        )
    if not os.access(exe_path, os.X_OK):
        try:
            os.chmod(exe_path, 0o755)
        except OSError as exc:
            raise LaunchError(f"engine executable is not executable and could not be fixed: {exc}") from exc

    save_dir, home = _ensure_save_dirs(mod_id)
    values = {
        "mod_dir": str(mod_dir),
        "mod_id": mod_id,
        "mod_name": str(record.get("name", mod_id)),
        "home": str(home),
        "save_dir": str(save_dir),
        "app_dir": str(config.app_dir()),
        "engine_dir": str(engine_base),
        "song": song or "",
        "data_root": str(config.data_root()),
    }
    args = _build_args(list(launch.get("args", [])), values)
    if song:
        args.extend(_build_args(list(launch.get("optional_song_args", [])), values))

    env = os.environ.copy()
    env.update(
        {
            "HOME": str(home),
            "USER": env.get("USER", "root"),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_STATE_HOME": str(home / ".local" / "state"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "TMPDIR": str(save_dir / "tmp"),
            "FUNKSTATION_MOD_ID": mod_id,
            "FUNKSTATION_SAVE_DIR": str(save_dir),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    for key, value in (launch.get("env") or {}).items():
        env[str(key)] = _substitute(str(value), values)

    # Optional engine mods-folder link (for engines that load mods from a folder).
    link_rel = launch.get("mod_link")
    link_path: Path | None = None
    if isinstance(link_rel, str) and link_rel:
        link_path = (engine_base / _substitute(link_rel, values)).resolve()
        try:
            link_path.relative_to(engine_base.resolve())
        except ValueError as exc:
            raise LaunchError("engine mod_link escapes the engine folder") from exc
        link_path.parent.mkdir(parents=True, exist_ok=True)
        if link_path.is_symlink() or link_path.exists():
            if link_path.is_symlink():
                link_path.unlink()
            else:
                raise LaunchError(f"engine mod link target already exists: {link_path}")
        link_path.symlink_to(mod_dir.resolve())

    from . import music

    music.suspend_for_game()
    started = util.now_iso()
    _log(f"launch start mod={mod_id} version={version_id} engine={engine_id} song={song or '-'} argv={exe_path} {' '.join(args)}")
    env_preview = f"HOME={home}"
    try:
        completed = subprocess.run([str(exe_path)] + args, cwd=str(engine_base), env=env)
        rc = int(completed.returncode)
    except OSError as exc:
        _log(f"launch failed mod={mod_id} error={exc}")
        rc = 127
        music.resume_after_game()
        if link_path is not None and link_path.is_symlink():
            link_path.unlink()
        raise LaunchError(f"could not start the engine: {exc}") from exc
    finally:
        if link_path is not None and link_path.is_symlink():
            try:
                link_path.unlink()
            except OSError:
                pass
    _log(f"launch end mod={mod_id} exit={rc} started={started} ({env_preview})")
    library.record_launch(mod_id, rc)
    if rc == 0:
        music.resume_after_game()
    else:
        music.resume_after_game()
    return rc


def es_play(token_path: str) -> int:
    """Entry point used by EmulationStation launchers (reads a mod id from a token file)."""
    try:
        raw = Path(token_path).read_text(encoding="utf-8").strip()
    except OSError as exc:
        _log(f"ES launch token unreadable: {token_path}: {exc}")
        return 1
    mod_id = raw.splitlines()[0].strip() if raw else ""
    try:
        rc = launch_mod(mod_id)
    except LaunchError as exc:
        _log(f"ES launch refused mod={mod_id}: {exc}")
        print(f"FunkStation: {exc}", flush=True)
        return 1
    return rc


def es_engine(token_path: str) -> int:
    """Entry point for engine entries in EmulationStation (runs the built-in demo)."""
    try:
        raw = Path(token_path).read_text(encoding="utf-8").strip()
    except OSError as exc:
        _log(f"ES engine token unreadable: {token_path}: {exc}")
        return 1
    engine_id = raw.splitlines()[0].strip() if raw else ""
    try:
        adapter = engines.get_adapter(engine_id)
    except engines.EngineError as exc:
        _log(f"ES engine refused: {exc}")
        return 1
    demo = adapter.get("demo") or {}
    demo_mod = demo.get("mod_id")
    if demo_mod:
        try:
            return launch_mod(str(demo_mod), song=demo.get("song"))
        except LaunchError as exc:
            _log(f"ES engine demo refused engine={engine_id}: {exc}")
            print(f"FunkStation: {exc}", flush=True)
            return 1
    _log(f"ES engine {engine_id} has no demo mod; nothing to launch")
    return 0
