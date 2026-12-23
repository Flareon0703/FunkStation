"""KDE Plasma Desktop Mode control (based on the verified poc/kde-labwc design).

The Arch rootfs and launch scripts live in <data-root>/desktop/. Desktop Mode
runs real Plasma 6 as UID 1000 inside a private mount namespace, nested as a
fullscreen KWin window in Batocera's labwc session. F1 in EmulationStation
opens Desktop Mode when the rootfs is installed; exiting Plasma returns to
Gaming Mode without a reboot.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any

from . import config

PLASMA_BIN = "usr/bin/startplasma-wayland"


class DesktopError(RuntimeError):
    """Raised when a Desktop Mode action cannot run."""


def desktop_dir() -> Path:
    return config.path("desktop")


def rootfs_path() -> Path:
    return desktop_dir() / "rootfs"


def plasma_installed() -> bool:
    return (rootfs_path() / PLASMA_BIN).is_file()


def plasma_running() -> bool:
    """True when a startplasma-wayland process is running (read from /proc)."""
    proc = Path("/proc")
    if not proc.is_dir():
        return False
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            cmdline = (entry / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if cmdline.startswith("/usr/bin/startplasma-wayland"):
            return True
    return False


def status() -> dict[str, Any]:
    return {
        "installed": plasma_installed(),
        "running": plasma_running(),
        "rootfs": str(rootfs_path()),
        "launch_script": str(desktop_dir() / "fs-desktop-launch.sh"),
        "exit_script": str(desktop_dir() / "fs-desktop-exit.sh"),
        "f1_script": str(desktop_dir() / "fs-f1.sh"),
    }


def status_text() -> str:
    state = status()
    if state["running"]:
        text = "running (KDE Plasma session active)"
    elif state["installed"]:
        text = "installed, not running (press F1 in Gaming Mode to open it)"
    else:
        text = "not installed (F1 opens the file manager until Desktop Mode is installed)"
    return text


def _script(name: str) -> Path:
    candidate = desktop_dir() / name
    if not candidate.is_file():
        raise DesktopError(
            f"{name} is missing from {desktop_dir()}; run 'funkstation recover' or reinstall the FunkStation files"
        )
    return candidate


def _run(name: str) -> int:
    script = _script(name)
    env = os.environ.copy()
    env.setdefault("FUNKSTATION_ROOT", str(config.data_root()))
    env.setdefault("FUNKSTATION_APP", str(config.app_dir()))
    completed = subprocess.run(["/bin/bash", str(script)], env=env)
    return int(completed.returncode)


def install() -> int:
    """Download and build the KDE Plasma Arch rootfs (needs internet, ~2.4 GB)."""
    return _run("fs-desktop-install.sh")


def launch() -> int:
    """Start Desktop Mode. Blocks until Plasma exits and Gaming Mode returns."""
    if not plasma_installed():
        raise DesktopError(
            "the KDE Plasma rootfs is not installed. Run 'funkstation desktop install' with internet access first."
        )
    return _run("fs-desktop-launch.sh")


def exit_session() -> int:
    """Ask Plasma to log out; the launcher then returns to Gaming Mode."""
    return _run("fs-desktop-exit.sh")


def is_f1_dispatcher(text: str) -> bool:
    return bool(re.search(r"FunkStation F1 dispatcher", text))
