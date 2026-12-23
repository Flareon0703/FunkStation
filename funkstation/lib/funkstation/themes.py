"""Data-only theme system.

A theme is a folder with a theme.json file and optional data assets (images,
fonts, startup artwork, sound pack). Themes cannot contain scripts or
executables and they never supply launch commands. Applying a theme renders
the EmulationStation theme from FunkStation's own template with the theme's
palette and assets, so the theme cannot inject XML or code.
"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Any

from . import config, util

THEME_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,47}$")
COLOUR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
PALETTE_KEYS = (
    "background",
    "background2",
    "primary",
    "secondary",
    "pink",
    "blue",
    "text",
    "muted",
    "accent",
)
LAYOUTS = ("classic", "centered")
TRANSITIONS = ("fade", "instant", "slide")
ASSET_LIMITS = {
    "background": (".png", ".jpg", ".jpeg", ".webp"),
    "logo": (".png", ".jpg", ".jpeg", ".webp"),
    "startup_art": (".png", ".jpg", ".jpeg"),
    "font": (".ttf", ".otf"),
}
MAX_ASSET_BYTES = 20 * 1024**2
FORBIDDEN_SUFFIXES = {
    ".sh", ".bash", ".py", ".pl", ".rb", ".js", ".lua", ".exe", ".bat", ".cmd",
    ".com", ".so", ".dll", ".bin", ".elf", ".desktop", ".service",
}


class ThemeError(ValueError):
    """Raised for invalid themes."""


def _builtin_themes_dir() -> Path:
    return config.app_dir() / "themes"


def _user_themes_dir() -> Path:
    return config.path("themes")


def _theme_dirs() -> dict[str, Path]:
    themes: dict[str, Path] = {}
    for base in (_builtin_themes_dir(), _user_themes_dir()):
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if child.is_dir() and THEME_ID_RE.match(child.name):
                themes[child.name] = child
    return themes


def _read_theme(folder: Path) -> dict[str, Any]:
    data = util.load_json(folder / "theme.json")
    if not isinstance(data, dict):
        raise ThemeError(f"theme.json is missing or invalid in {folder.name}")
    return data


def validate_theme(folder: Path | str, *, check_name: bool = True) -> list[str]:
    """Return a list of problems in a theme folder. Empty means valid."""
    base = Path(folder)
    errors: list[str] = []
    if not base.is_dir():
        return [f"theme folder not found: {base}"]
    if check_name and not THEME_ID_RE.match(base.name):
        errors.append("theme folder name must match ^[a-z0-9][a-z0-9-]{1,47}$")
    data = util.load_json(base / "theme.json")
    if not isinstance(data, dict):
        return errors + ["theme.json is missing or not valid JSON"]
    if not str(data.get("name", "")).strip():
        errors.append("name is required")
    palette = data.get("palette")
    if not isinstance(palette, dict):
        errors.append("palette must be an object")
    else:
        for key in PALETTE_KEYS:
            value = palette.get(key)
            if not isinstance(value, str) or not COLOUR_RE.match(value):
                errors.append(f"palette.{key} must be a #rrggbb colour")
    if data.get("layout", "classic") not in LAYOUTS:
        errors.append(f"layout must be one of: {', '.join(LAYOUTS)}")
    if data.get("transition", "fade") not in TRANSITIONS:
        errors.append(f"transition must be one of: {', '.join(TRANSITIONS)}")
    for key, suffix in ASSET_LIMITS.items():
        rel = data.get(key)
        if rel is None:
            continue
        if not isinstance(rel, str) or not rel:
            errors.append(f"{key} must be a relative path")
            continue
        candidate = (base / rel).resolve()
        try:
            candidate.relative_to(base.resolve())
        except ValueError:
            errors.append(f"{key} escapes the theme folder")
            continue
        if candidate.is_symlink() or not candidate.is_file():
            errors.append(f"{key} file not found: {rel}")
            continue
        if candidate.suffix.lower() not in suffix:
            errors.append(f"{key} has an unsupported file type: {candidate.suffix}")
            continue
        if candidate.stat().st_size > MAX_ASSET_BYTES:
            errors.append(f"{key} is larger than 20 MB")
    sounds = data.get("sounds")
    if sounds is not None:
        if not isinstance(sounds, list):
            errors.append("sounds must be a list of relative paths")
        else:
            for rel in sounds:
                candidate = (base / str(rel)).resolve()
                try:
                    candidate.relative_to(base.resolve())
                except ValueError:
                    errors.append("a sound file escapes the theme folder")
                    continue
                if candidate.suffix.lower() not in (".wav", ".ogg") or not candidate.is_file():
                    errors.append(f"sound must be an existing .wav or .ogg file: {rel}")
    # Themes are data only: reject scripts, executables, symlinks and unknown files.
    for current, dirs, names in os.walk(base, followlinks=False):
        for name in dirs + names:
            full = Path(current) / name
            if full.is_symlink():
                errors.append(f"symbolic links are not allowed: {full.relative_to(base).as_posix()}")
                continue
            if name in dirs:
                continue
            suffix = full.suffix.lower()
            if suffix in FORBIDDEN_SUFFIXES:
                errors.append(f"themes may not contain scripts or executables: {full.relative_to(base).as_posix()}")
    return errors


def get_theme(theme_id: str) -> dict[str, Any]:
    """Return a theme definition with its folder and asset paths."""
    if not THEME_ID_RE.match(theme_id or ""):
        raise ThemeError(f"invalid theme id: {theme_id!r}")
    folders = _theme_dirs()
    if theme_id not in folders:
        raise ThemeError(f"theme not found: {theme_id}")
    folder = folders[theme_id]
    problems = validate_theme(folder)
    if problems:
        raise ThemeError("invalid theme: " + "; ".join(problems))
    data = _read_theme(folder)
    theme = dict(data)
    theme["id"] = theme_id
    theme.setdefault("layout", "classic")
    theme.setdefault("transition", "fade")
    theme["folder"] = str(folder)
    assets: dict[str, str] = {}
    for key in ("background", "logo", "startup_art", "font"):
        rel = data.get(key)
        if rel:
            assets[key] = str((folder / rel).resolve())
    theme["assets"] = assets
    theme["sound_files"] = [str((folder / rel).resolve()) for rel in data.get("sounds", []) or []]
    return theme


def list_themes() -> list[dict[str, Any]]:
    """Built-in and user themes with their validity state."""
    rows: list[dict[str, Any]] = []
    for theme_id, folder in _theme_dirs().items():
        data = util.load_json(folder / "theme.json") or {}
        problems = validate_theme(folder)
        rows.append(
            {
                "id": theme_id,
                "name": str(data.get("name", theme_id)),
                "version": str(data.get("version", "")),
                "builtin": str(folder).startswith(str(_builtin_themes_dir())),
                "valid": not problems,
                "problems": problems,
                "description": str(data.get("description", "")),
            }
        )
    return sorted(rows, key=lambda row: (not row["builtin"], row["name"].lower()))


def active_theme() -> str:
    data = util.load_json(config.path("settings", "theme.json"), {})
    if isinstance(data, dict) and data.get("active"):
        return str(data["active"])
    return "funkstation-neon"


def apply_theme(theme_id: str) -> dict[str, Any]:
    """Validate a theme and render it for EmulationStation."""
    theme = get_theme(theme_id)
    from . import frontend

    frontend.apply_theme(theme)
    data = {"active": theme_id, "applied": util.now_iso()}
    util.save_json(config.path("settings", "theme.json"), data)
    util.log_event("themes", f"applied theme {theme_id}")
    return {"id": theme_id, "name": theme.get("name", theme_id), "applied": data["applied"]}


def import_theme(folder: Path | str, theme_id: str | None = None) -> dict[str, Any]:
    """Copy a user theme folder into the user theme store after validation."""
    source = Path(folder)
    if not source.is_dir():
        raise ThemeError(f"folder not found: {source}")
    target_id = theme_id or source.name
    if not THEME_ID_RE.match(target_id):
        raise ThemeError("theme id must match ^[a-z0-9][a-z0-9-]{1,47}$")
    staging = _user_themes_dir() / f".import-{util.new_id()}"
    try:
        shutil.copytree(source, staging, symlinks=False, ignore=shutil.ignore_patterns("*.sh", "*.py", "*.exe", "*.so"))
        problems = validate_theme(staging, check_name=False)
        if problems:
            raise ThemeError("invalid theme: " + "; ".join(problems))
        target = _user_themes_dir() / target_id
        if target.exists():
            shutil.rmtree(target)
        staging.rename(target)
        return {"id": target_id, "path": str(target)}
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
