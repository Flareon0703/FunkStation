"""Paths and configuration for FunkStation.

Environment overrides (used by tests and by the build tools):
  FUNKSTATION_ROOT       data root, default /userdata/funkstation
  FUNKSTATION_APP        app directory (code, adapters, theme template)
  FUNKSTATION_ROMS       EmulationStation ROM directory, default <root>/../roms
  FUNKSTATION_ES_CONFIG  EmulationStation user config dir
  FUNKSTATION_THEMES     EmulationStation user theme dir, default <root>/../themes
"""
from __future__ import annotations

import os
from pathlib import Path

VERSION = "0.1.0-alpha"

# LAYOUT lists the persistent directories required under the data root.
LAYOUT = (
    "engines",
    "mods",
    "collections",
    "artwork",
    "themes",
    "music",
    "music/library",
    "music/presets",
    "screenshots",
    "saves",
    "settings",
    "logs",
    "downloads",
    "downloads/sources",
    "desktop",
)


def app_dir() -> Path:
    """Directory that holds bin/, lib/, adapters/, frontend/ and themes/."""
    if os.environ.get("FUNKSTATION_APP"):
        return Path(os.environ["FUNKSTATION_APP"]).resolve()
    return Path(__file__).resolve().parents[2]


def data_root() -> Path:
    """Persistent FunkStation data root."""
    return Path(os.environ.get("FUNKSTATION_ROOT", "/userdata/funkstation"))


def path(*parts: str) -> Path:
    """Path inside the data root."""
    return data_root().joinpath(*parts)


def roms_dir() -> Path:
    """EmulationStation ROM directory (Batocera keeps it at /userdata/roms)."""
    value = os.environ.get("FUNKSTATION_ROMS")
    if value:
        return Path(value)
    return data_root().parent / "roms"


def es_config_dir() -> Path:
    """EmulationStation user configuration directory."""
    value = os.environ.get("FUNKSTATION_ES_CONFIG")
    if value:
        return Path(value)
    return data_root().parent / "system" / "configs" / "emulationstation"


def es_themes_dir() -> Path:
    """EmulationStation user theme directory."""
    value = os.environ.get("FUNKSTATION_THEMES")
    if value:
        return Path(value)
    return data_root().parent / "themes"


def splash_dir() -> Path:
    """Batocera boot splash directory (files are copied to /boot/splash at boot)."""
    value = os.environ.get("FUNKSTATION_SPLASH")
    if value:
        return Path(value)
    return data_root().parent / "splash"


def ensure_layout() -> None:
    """Create the persistent directory layout if it does not exist."""
    for name in LAYOUT:
        path(name).mkdir(parents=True, exist_ok=True)
