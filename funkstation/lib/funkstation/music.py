"""Gaming Mode menu music: track library, playlists and a small mpv-backed daemon.

The daemon owns one mpv process (audio only) and exposes a JSON-lines Unix
socket in settings/music.sock. It supports continuous playback, pause/resume,
previous/next, shuffle, repeat (off/all/one), volume, track information,
playlists and local import. Mod launches call suspend/resume so menu music
stops during a game and continues afterwards.

No copyrighted music is bundled. The default track is an original FunkStation
instrumental; the 'requested' playlist holds metadata only until the user
supplies their own instrumental files in music/presets/.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import random
import selectors
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from . import config, util

AUDIO_EXTENSIONS = {".mp3", ".ogg", ".oga", ".opus", ".wav", ".flac"}
MAX_TRACK_BYTES = 200 * 1024**2
DEFAULT_PLAYLIST = "default"
PRESET_PLAYLIST = "requested"
PRESETS = (
    ("sporting", "Sporting (Matt)"),
    ("boxing-match", "Boxing Match (Matt)"),
    ("run", "Run (Bob)"),
    ("bliss", "Bliss (SimpGirl)"),
    ("tsukareta", "Tsukareta (B-Side), FNF Manny Edition"),
)
REPEAT_MODES = ("off", "all", "one")


class MusicError(RuntimeError):
    """Raised for music library or player errors."""


# --------------------------------------------------------------------------
# Library storage
# --------------------------------------------------------------------------

def music_dir() -> Path:
    return config.path("music")


def _library_file() -> Path:
    return music_dir() / "library.json"


def _default_library() -> dict[str, Any]:
    return {
        "format": 1,
        "tracks": {},
        "playlists": {
            DEFAULT_PLAYLIST: {
                "id": DEFAULT_PLAYLIST,
                "name": "FunkStation Default",
                "tracks": [],
                "created": util.now_iso(),
                "builtin": True,
            },
            PRESET_PLAYLIST: {
                "id": PRESET_PLAYLIST,
                "name": "Requested Instrumentals (user import)",
                "tracks": [],
                "created": util.now_iso(),
                "builtin": True,
            },
        },
        "settings": {"shuffle": False, "repeat": "all", "volume": 70, "playlist": DEFAULT_PLAYLIST},
    }


def _load() -> dict[str, Any]:
    data = util.load_json(_library_file())
    base = _default_library()
    if not isinstance(data, dict):
        return base
    base["tracks"] = data.get("tracks", {}) if isinstance(data.get("tracks"), dict) else {}
    if isinstance(data.get("playlists"), dict):
        for key, value in data["playlists"].items():
            if isinstance(value, dict) and isinstance(value.get("tracks"), list):
                base["playlists"][key] = value
    if isinstance(data.get("settings"), dict):
        base["settings"].update(data["settings"])
    if base["settings"].get("repeat") not in REPEAT_MODES:
        base["settings"]["repeat"] = "all"
    base["settings"]["volume"] = max(0, min(100, int(base["settings"].get("volume", 70))))
    if base["settings"].get("playlist") not in base["playlists"]:
        base["settings"]["playlist"] = DEFAULT_PLAYLIST
    return base


def _save(data: dict[str, Any]) -> None:
    util.save_json(_library_file(), data)


def _supported_audio(path: Path) -> bool:
    """Check extension, size and file signature of a local audio file."""
    if path.suffix.lower() not in AUDIO_EXTENSIONS or not path.is_file() or path.is_symlink():
        return False
    try:
        if path.stat().st_size == 0 or path.stat().st_size > MAX_TRACK_BYTES:
            return False
        with open(path, "rb") as handle:
            head = handle.read(12)
    except OSError:
        return False
    ext = path.suffix.lower()
    if ext == ".wav":
        return head[:4] == b"RIFF" and head[8:12] == b"WAVE"
    if ext in (".ogg", ".oga", ".opus"):
        return head[:4] == b"OggS"
    if ext == ".flac":
        return head[:4] == b"fLaC"
    if ext == ".mp3":
        return head[:3] == b"ID3" or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)
    return False


def _title_from_filename(path: Path) -> str:
    stem = path.stem.replace("_", " ").replace("-", " ").strip()
    return stem.title() if stem else path.name


def ensure_defaults() -> None:
    """Register the bundled original track and any user-supplied preset files."""
    library = _load()
    changed = False
    builtin_audio = None
    for ext in (".ogg", ".opus", ".mp3", ".wav", ".flac"):
        candidate = music_dir() / "library" / f"neon-circuit{ext}"
        if candidate.is_file():
            builtin_audio = candidate
            break
    if builtin_audio and "neon-circuit" not in library["tracks"]:
        library["tracks"]["neon-circuit"] = {
            "id": "neon-circuit",
            "file": f"library/{builtin_audio.name}",
            "title": "Neon Circuit",
            "artist": "FunkStation Originals",
            "added": util.now_iso(),
            "source": "bundled original instrumental",
            "licence": "CC-BY-4.0 (original FunkStation work)",
        }
        changed = True
    if "neon-circuit" in library["tracks"] and "neon-circuit" not in library["playlists"][DEFAULT_PLAYLIST]["tracks"]:
        library["playlists"][DEFAULT_PLAYLIST]["tracks"].append("neon-circuit")
        changed = True
    for slug, title in PRESETS:
        track_id = f"preset-{slug}"
        found = None
        for ext in sorted(AUDIO_EXTENSIONS):
            candidate = music_dir() / "presets" / f"{slug}{ext}"
            if _supported_audio(candidate):
                found = candidate
                break
        if found and track_id not in library["tracks"]:
            library["tracks"][track_id] = {
                "id": track_id,
                "file": f"presets/{found.name}",
                "title": title,
                "artist": title.split(" (")[-1].rstrip(")") if " (" in title else "",
                "added": util.now_iso(),
                "source": "user-supplied instrumental",
                "licence": "user-supplied; not distributed by FunkStation",
            }
            library["playlists"][PRESET_PLAYLIST]["tracks"].append(track_id)
            changed = True
    if changed:
        _save(library)


def import_track(
    path: Path | str,
    *,
    title: str | None = None,
    artist: str | None = None,
    playlist: str | None = None,
) -> dict[str, Any]:
    """Import a local audio file into the FunkStation music library."""
    source = Path(path)
    if not _supported_audio(source):
        raise MusicError(
            "unsupported or invalid audio file; use MP3, OGG/Opus, WAV or FLAC up to 200 MB"
        )
    ensure_defaults()
    library = _load()
    digest = util.sha256_file(source)[:8]
    slug = util.slugify(title or source.stem, "track")
    track_id = f"{slug}-{digest}"
    if track_id in library["tracks"]:
        track = library["tracks"][track_id]
    else:
        target_dir = music_dir() / "library"
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{track_id}{source.suffix.lower()}"
        shutil.copyfile(source, target)
        os.chmod(target, 0o644)
        track = {
            "id": track_id,
            "file": f"library/{target.name}",
            "title": (title or _title_from_filename(source))[:120],
            "artist": (artist or "Unknown artist")[:120],
            "added": util.now_iso(),
            "source": "local import",
            "licence": "user-supplied",
        }
        library["tracks"][track_id] = track
    if playlist:
        playlist_id = _resolve_playlist(library, playlist)
        if track_id not in library["playlists"][playlist_id]["tracks"]:
            library["playlists"][playlist_id]["tracks"].append(track_id)
    _save(library)
    _notify_reload()
    return track


def _resolve_playlist(library: dict[str, Any], name_or_id: str) -> str:
    key = util.slugify(name_or_id, "playlist")
    if key in library["playlists"]:
        return key
    for playlist_id, playlist in library["playlists"].items():
        if str(playlist.get("name", "")).lower() == name_or_id.lower():
            return playlist_id
    raise MusicError(f"playlist not found: {name_or_id}")


def create_playlist(name: str) -> dict[str, Any]:
    ensure_defaults()
    library = _load()
    display = name.strip()
    if not display:
        raise MusicError("the playlist name must not be empty")
    playlist_id = util.slugify(display, "playlist")
    if playlist_id in library["playlists"]:
        raise MusicError(f"playlist already exists: {library['playlists'][playlist_id]['name']}")
    playlist = {"id": playlist_id, "name": display[:60], "tracks": [], "created": util.now_iso()}
    library["playlists"][playlist_id] = playlist
    _save(library)
    return playlist


def delete_playlist(name: str) -> None:
    library = _load()
    playlist_id = _resolve_playlist(library, name)
    if library["playlists"][playlist_id].get("builtin"):
        raise MusicError("built-in playlists cannot be deleted")
    del library["playlists"][playlist_id]
    if library["settings"].get("playlist") == playlist_id:
        library["settings"]["playlist"] = DEFAULT_PLAYLIST
    _save(library)
    _notify_reload()


def add_to_playlist(playlist: str, track_id: str) -> dict[str, Any]:
    library = _load()
    playlist_id = _resolve_playlist(library, playlist)
    if track_id not in library["tracks"]:
        raise MusicError(f"track not found: {track_id}")
    if track_id not in library["playlists"][playlist_id]["tracks"]:
        library["playlists"][playlist_id]["tracks"].append(track_id)
        _save(library)
        _notify_reload()
    return library["playlists"][playlist_id]


def remove_from_playlist(playlist: str, track_id: str) -> dict[str, Any]:
    library = _load()
    playlist_id = _resolve_playlist(library, playlist)
    playlist_data = library["playlists"][playlist_id]
    playlist_data["tracks"] = [t for t in playlist_data["tracks"] if t != track_id]
    _save(library)
    _notify_reload()
    return playlist_data


def list_playlists() -> list[dict[str, Any]]:
    ensure_defaults()
    library = _load()
    rows = []
    for playlist in library["playlists"].values():
        rows.append(
            {
                "id": playlist["id"],
                "name": playlist["name"],
                "count": len([t for t in playlist["tracks"] if t in library["tracks"]]),
                "builtin": bool(playlist.get("builtin")),
            }
        )
    return rows


def list_tracks() -> list[dict[str, Any]]:
    ensure_defaults()
    library = _load()
    return [library["tracks"][key] for key in sorted(library["tracks"], key=lambda k: library["tracks"][k]["title"].lower())]


def preset_status() -> list[dict[str, Any]]:
    """Show which requested instrumentals the user has supplied."""
    ensure_defaults()
    library = _load()
    rows = []
    for slug, title in PRESETS:
        track_id = f"preset-{slug}"
        available = track_id in library["tracks"]
        rows.append(
            {
                "slug": slug,
                "title": title,
                "available": available,
                "file": f"music/presets/{slug}.<ogg|mp3|wav|flac|opus>",
            }
        )
    return rows


def queue_for(playlist_id: str, *, shuffle: bool = False, rng: random.Random | None = None) -> list[str]:
    """Return the ordered list of playable track ids for a playlist."""
    library = _load()
    if playlist_id not in library["playlists"]:
        raise MusicError(f"playlist not found: {playlist_id}")
    ids: list[str] = []
    for track_id in library["playlists"][playlist_id]["tracks"]:
        track = library["tracks"].get(track_id)
        if not track:
            continue
        if (music_dir() / track["file"]).is_file():
            ids.append(track_id)
    if shuffle:
        (rng or random).shuffle(ids)
    return ids


def _track_file(library: dict[str, Any], track_id: str) -> Path | None:
    track = library["tracks"].get(track_id)
    if not track:
        return None
    candidate = (music_dir() / track["file"]).resolve()
    try:
        candidate.relative_to(music_dir().resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def _write_m3u(path: Path, queue: list[str]) -> None:
    library = _load()
    lines = ["#EXTM3U"]
    for track_id in queue:
        track_file = _track_file(library, track_id)
        if not track_file:
            continue
        track = library["tracks"][track_id]
        title = str(track.get("title", track_id)).replace("\n", " ")
        artist = str(track.get("artist", "")).replace("\n", " ")
        lines.append(f"#EXTINF:-1,{artist} - {title}" if artist else f"#EXTINF:-1,{title}")
        lines.append(str(track_file))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------
# Daemon socket helpers
# --------------------------------------------------------------------------

def _sock_path() -> Path:
    return config.path("settings", "music.sock")


def _state_file() -> Path:
    return config.path("settings", "music_state.json")


def _mpv_sock() -> Path:
    return config.path("settings", "mpv-music.sock")


def send_command(command: dict[str, Any], timeout: float = 5.0) -> dict[str, Any]:
    if not hasattr(socket, "AF_UNIX"):
        raise MusicError("the music player is not available on this system (no UNIX sockets)")
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect(str(_sock_path()))
        sock.sendall((json.dumps(command) + "\n").encode("utf-8"))
        buffer = b""
        while b"\n" not in buffer:
            chunk = sock.recv(65536)
            if not chunk:
                break
            buffer += chunk
    except OSError as exc:
        raise MusicError(
            "the music player is not running; start it with: funkstation music start"
        ) from exc
    finally:
        sock.close()
    if not buffer.strip():
        raise MusicError("the music player closed the connection without a reply")
    try:
        reply = json.loads(buffer.split(b"\n", 1)[0].decode("utf-8"))
    except ValueError as exc:
        raise MusicError("invalid reply from the music player") from exc
    if not reply.get("ok"):
        raise MusicError(str(reply.get("error", "music command failed")))
    return reply


def daemon_running() -> bool:
    try:
        send_command({"cmd": "ping"}, timeout=2.0)
        return True
    except MusicError:
        return False


def start_daemon(wait: float = 15.0) -> dict[str, Any]:
    """Start the music daemon if needed and return its status."""
    if daemon_running():
        return status()
    log_path = config.path("logs", "music.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = open(log_path, "a", encoding="utf-8")
    env = os.environ.copy()
    env.setdefault("FUNKSTATION_ROOT", str(config.data_root()))
    env.setdefault("FUNKSTATION_APP", str(config.app_dir()))
    subprocess.Popen(
        [sys.executable, "-m", "funkstation.music", "--daemon"],
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=log,
        start_new_session=True,
        env=env,
        close_fds=True,
    )
    deadline = time.time() + wait
    while time.time() < deadline:
        time.sleep(0.25)
        if daemon_running():
            return status()
    raise MusicError("the music player did not start; see logs/music.log")


def status() -> dict[str, Any]:
    try:
        return send_command({"cmd": "status"})
    except MusicError:
        saved = util.load_json(_state_file(), {})
        if not isinstance(saved, dict):
            saved = {}
        saved = dict(saved)
        saved.update({"ok": True, "running": False})
        return saved


def _notify_reload() -> None:
    try:
        if daemon_running():
            send_command({"cmd": "reload"}, timeout=3.0)
    except MusicError:
        pass


def suspend_for_game() -> None:
    """Stop menu music for a launch and remember the position for resume."""
    try:
        if daemon_running():
            send_command({"cmd": "suspend"}, timeout=3.0)
    except MusicError as exc:
        util.log_event("music", f"suspend skipped: {exc}")


def resume_after_game() -> None:
    """Resume menu music after a mod exits."""
    try:
        if daemon_running():
            send_command({"cmd": "resume"}, timeout=3.0)
    except MusicError as exc:
        util.log_event("music", f"resume skipped: {exc}")


# --------------------------------------------------------------------------
# Daemon implementation (mpv JSON IPC)
# --------------------------------------------------------------------------

def _find_mpv() -> str | None:
    override = os.environ.get("FUNKSTATION_MPV")
    if override and Path(override).is_file():
        return override
    return shutil.which("mpv") or ("/usr/bin/mpv" if Path("/usr/bin/mpv").is_file() else None)


class _Mpv:
    """Minimal synchronous mpv JSON IPC client."""

    def __init__(self, socket_path: Path):
        self.socket_path = socket_path
        self.sock: socket.socket | None = None
        self.buffer = b""
        self.request_id = 0

    def connect(self, timeout: float = 10.0) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.socket_path.exists():
                try:
                    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    sock.settimeout(5.0)
                    sock.connect(str(self.socket_path))
                    self.sock = sock
                    self.buffer = b""
                    return True
                except OSError:
                    pass
            time.sleep(0.15)
        return False

    def close(self) -> None:
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None

    def _read_line(self) -> dict[str, Any] | None:
        while b"\n" not in self.buffer:
            assert self.sock is not None
            chunk = self.sock.recv(65536)
            if not chunk:
                return None
            self.buffer += chunk
        line, self.buffer = self.buffer.split(b"\n", 1)
        if not line.strip():
            return self._read_line()
        try:
            return json.loads(line.decode("utf-8", "replace"))
        except ValueError:
            return {}

    def command(self, *args: Any) -> Any:
        if not self.sock:
            raise MusicError("mpv is not connected")
        self.request_id += 1
        request_id = self.request_id
        self.sock.sendall((json.dumps({"command": list(args), "request_id": request_id}) + "\n").encode())
        while True:
            message = self._read_line()
            if message is None:
                raise MusicError("mpv connection closed")
            if message.get("request_id") == request_id:
                if message.get("error") not in ("success", None):
                    raise MusicError(f"mpv error: {message.get('error')}")
                return message.get("data")

    def get(self, prop: str, default: Any = None) -> Any:
        try:
            return self.command("get_property", prop)
        except MusicError:
            return default

    def set(self, prop: str, value: Any) -> None:
        try:
            self.command("set_property", prop, value)
        except MusicError as exc:
            util.log_event("music", f"mpv set {prop} failed: {exc}")


class MusicDaemon:
    """The music player daemon. Kept as a class so tests can drive its logic."""

    def __init__(self) -> None:
        self.mpv_bin = _find_mpv()
        self.mpv: _Mpv | None = None
        self.process: subprocess.Popen[bytes] | None = None
        self.library = _load()
        self.settings: dict[str, Any] = dict(self.library["settings"])
        self.queue: list[str] = []
        self.state: dict[str, Any] = {
            "running": True,
            "playing": False,
            "paused": False,
            "suspended": False,
            "resume": None,
            "track": None,
            "playlist": self.settings["playlist"],
            "playlist_pos": 0,
            "playlist_count": 0,
        }
        self.server: socket.socket | None = None
        self._running = True

    # -- persistence -------------------------------------------------------
    def _persist(self) -> None:
        state = dict(self.state)
        state.pop("resume", None)
        state["updated"] = util.now_iso()
        state["running"] = True
        try:
            util.save_json(_state_file(), state)
        except OSError:
            pass

    # -- mpv lifecycle -----------------------------------------------------
    def start_mpv(self) -> None:
        if not self.mpv_bin:
            raise MusicError("mpv is not installed")
        for path in (_mpv_sock(), _sock_path()):
            if path.exists():
                path.unlink()
        cfg_dir = config.path("settings", "mpv-music")
        cfg_dir.mkdir(parents=True, exist_ok=True)
        log = open(config.path("logs", "music-mpv.log"), "a", encoding="utf-8")
        args = [
            self.mpv_bin,
            "--no-config",
            "--idle=yes",
            "--no-video",
            "--no-terminal",
            "--msg-level=all=error",
            "--audio-display=no",
            "--volume=" + str(self.settings["volume"]),
            "--input-ipc-server=" + str(_mpv_sock()),
        ]
        self.process = subprocess.Popen(
            args, stdin=subprocess.DEVNULL, stdout=log, stderr=log, close_fds=True
        )
        self.mpv = _Mpv(_mpv_sock())
        if not self.mpv.connect(10.0):
            raise MusicError("mpv did not open its control socket")
        self._apply_repeat()

    def stop_mpv(self) -> None:
        if self.mpv:
            try:
                self.mpv.command("quit")
            except MusicError:
                pass
            self.mpv.close()
            self.mpv = None
        if self.process:
            try:
                self.process.wait(timeout=5)
            except Exception:
                self.process.kill()
            self.process = None
        for path in (_mpv_sock(),):
            try:
                if path.exists():
                    path.unlink()
            except OSError:
                pass

    # -- queue and playback -----------------------------------------------
    def _apply_repeat(self) -> None:
        if not self.mpv:
            return
        mode = self.settings.get("repeat", "all")
        if mode == "one":
            self.mpv.set("loop-file", "inf")
            self.mpv.set("loop-playlist", "no")
        elif mode == "all":
            self.mpv.set("loop-file", "no")
            self.mpv.set("loop-playlist", "inf")
        else:
            self.mpv.set("loop-file", "no")
            self.mpv.set("loop-playlist", "no")

    def _load_queue(self, start_pos: int = 0, start_time: float | None = None) -> None:
        if not self.mpv:
            return
        playlist_id = str(self.settings["playlist"])
        self.queue = queue_for(playlist_id, shuffle=bool(self.settings.get("shuffle")))
        m3u = config.path("settings", "music_queue.m3u")
        _write_m3u(m3u, self.queue)
        self.mpv.set("pause", False)
        if not self.queue:
            self.mpv.command("stop")
            return
        self.mpv.command("loadlist", str(m3u), "replace")
        start_pos = max(0, min(start_pos, len(self.queue) - 1))
        self.mpv.command("playlist-play-index", start_pos)
        if start_time and start_time > 0.2:
            try:
                self.mpv.command("seek", float(start_time), "absolute")
            except MusicError:
                pass
        self.mpv.set("pause", bool(self.state.get("paused")))

    def _current_pos(self) -> tuple[int, float]:
        if not self.mpv:
            return 0, 0.0
        pos = self.mpv.get("playlist-pos", 0)
        try:
            pos = int(pos) if pos is not None and int(pos) >= 0 else 0
        except (TypeError, ValueError):
            pos = 0
        try:
            time_pos = float(self.mpv.get("time-pos", 0.0) or 0.0)
        except (TypeError, ValueError):
            time_pos = 0.0
        return pos, time_pos

    def _refresh(self) -> None:
        assert self.mpv is not None
        self.library = _load()
        current = self.queue
        pos = self.mpv.get("playlist-pos", -1)
        count = self.mpv.get("playlist-count", 0) or 0
        track = None
        try:
            pos_int = int(pos) if pos is not None else -1
        except (TypeError, ValueError):
            pos_int = -1
        if 0 <= pos_int < len(current):
            track_id = current[pos_int]
            info = self.library["tracks"].get(track_id)
            if info:
                track = {
                    "id": track_id,
                    "title": info.get("title", track_id),
                    "artist": info.get("artist", ""),
                    "file": info.get("file", ""),
                    "duration": round(float(self.mpv.get("duration", 0.0) or 0.0), 1),
                    "position": round(float(self.mpv.get("time-pos", 0.0) or 0.0), 1),
                }
        self.state.update(
            {
                "playing": bool(count) and self.mpv.get("path") not in (None, ""),
                "paused": bool(self.mpv.get("pause", False)),
                "track": track,
                "playlist": self.settings["playlist"],
                "playlist_pos": pos_int if pos_int >= 0 else 0,
                "playlist_count": len(current),
                "shuffle": bool(self.settings.get("shuffle")),
                "repeat": self.settings.get("repeat", "all"),
                "volume": self.settings.get("volume", 70),
            }
        )

    # -- commands ----------------------------------------------------------
    def handle(self, request: dict[str, Any]) -> dict[str, Any]:
        cmd = str(request.get("cmd", ""))
        assert self.mpv is not None
        if cmd == "ping":
            return {"ok": True, "pong": True}
        if cmd == "status":
            self._refresh()
            reply = {"ok": True}
            reply.update(self.state)
            reply["queue"] = [
                {
                    "id": tid,
                    "title": self.library["tracks"].get(tid, {}).get("title", tid),
                    "artist": self.library["tracks"].get(tid, {}).get("artist", ""),
                }
                for tid in self.queue
            ]
            return reply
        if cmd in ("play", "start"):
            if request.get("playlist"):
                new_playlist = _resolve_playlist(self.library, str(request["playlist"]))
                self.settings["playlist"] = new_playlist
                self._save_settings()
                self.state["paused"] = False
                self._load_queue(0)
            elif not self.queue or self.mpv.get("playlist-count", 0) in (0, None):
                self.state["paused"] = False
                self.state["suspended"] = False
                self._load_queue(0)
            else:
                self.state["paused"] = False
                self.state["suspended"] = False
                self.mpv.set("pause", False)
        elif cmd == "pause":
            self.state["paused"] = True
            self.mpv.set("pause", True)
        elif cmd == "resume":
            self.state["paused"] = False
            self.mpv.set("pause", False)
        elif cmd == "toggle":
            paused = not bool(self.mpv.get("pause", False))
            self.state["paused"] = paused
            self.mpv.set("pause", paused)
        elif cmd == "next":
            self._refresh()
            if self.queue:
                pos = self.state["playlist_pos"]
                if pos + 1 < len(self.queue):
                    self.mpv.command("playlist-next")
                elif self.settings.get("repeat") == "all" and self.settings.get("repeat") != "one":
                    self.mpv.command("playlist-next")
                else:
                    self.mpv.command("playlist-next", "force")
        elif cmd == "prev":
            self.mpv.command("playlist-prev")
        elif cmd == "shuffle":
            value = request.get("value")
            old_pos, old_time = self._current_pos()
            current_track = self.queue[old_pos] if 0 <= old_pos < len(self.queue) else None
            was_paused = bool(self.mpv.get("pause", False))
            self.settings["shuffle"] = bool(value) if value is not None else not self.settings.get("shuffle")
            self._save_settings()
            self._load_queue(0)
            if current_track and current_track in self.queue:
                new_pos = self.queue.index(current_track)
                self.mpv.command("playlist-play-index", new_pos)
                if old_time > 0.2:
                    try:
                        self.mpv.command("seek", old_time, "absolute")
                    except MusicError:
                        pass
            self.mpv.set("pause", was_paused)
        elif cmd == "repeat":
            mode = str(request.get("value", "all"))
            if mode not in REPEAT_MODES:
                return {"ok": False, "error": f"repeat must be one of {', '.join(REPEAT_MODES)}"}
            self.settings["repeat"] = mode
            self._save_settings()
            self._apply_repeat()
        elif cmd == "volume":
            try:
                volume = max(0, min(100, int(request.get("value", self.settings["volume"]))))
            except (TypeError, ValueError):
                return {"ok": False, "error": "volume must be a number from 0 to 100"}
            self.settings["volume"] = volume
            self._save_settings()
            self.mpv.set("volume", volume)
        elif cmd == "playlist":
            playlist_id = _resolve_playlist(self.library, str(request.get("id", "")))
            self.settings["playlist"] = playlist_id
            self.state["paused"] = False
            self.state["suspended"] = False
            self._save_settings()
            self._load_queue(0)
        elif cmd == "reload":
            old_pos, old_time = self._current_pos()
            current_track = self.queue[old_pos] if 0 <= old_pos < len(self.queue) else None
            was_paused = bool(self.mpv.get("pause", False))
            self.library = _load()
            self._load_queue(0)
            if current_track and current_track in self.queue:
                self.mpv.command("playlist-play-index", self.queue.index(current_track))
                if old_time > 0.2:
                    try:
                        self.mpv.command("seek", old_time, "absolute")
                    except MusicError:
                        pass
            self.mpv.set("pause", was_paused)
        elif cmd == "suspend":
            pos, time_pos = self._current_pos()
            track_id = self.queue[pos] if 0 <= pos < len(self.queue) else None
            self.state["resume"] = {"track": track_id, "pos": pos, "time": time_pos}
            self.state["suspended"] = True
            self.state["playing"] = False
            self.mpv.command("stop")
        elif cmd == "resume":
            resume = self.state.get("resume")
            self.state["suspended"] = False
            if isinstance(resume, dict) and resume.get("track"):
                current_index = None
                if resume["track"] in self.queue:
                    current_index = self.queue.index(resume["track"])
                self.state["paused"] = False
                self._load_queue(current_index if current_index is not None else int(resume.get("pos", 0)), float(resume.get("time", 0.0)))
            else:
                self._load_queue(0)
            self.state["resume"] = None
        elif cmd == "stop":
            self.mpv.command("stop")
            self.state["paused"] = False
        elif cmd == "quit":
            self._running = False
            return {"ok": True, "bye": True}
        else:
            return {"ok": False, "error": f"unknown command: {cmd}"}
        self._refresh()
        self._persist()
        reply = {"ok": True}
        reply.update(self.state)
        return reply

    def _save_settings(self) -> None:
        library = _load()
        library["settings"].update(self.settings)
        _save(library)

    # -- server loop -------------------------------------------------------
    def serve(self) -> int:
        config.ensure_layout()
        ensure_defaults()
        try:
            self.start_mpv()
        except MusicError as exc:
            util.log_event("music", f"daemon could not start mpv: {exc}")
            return 1
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        if _sock_path().exists():
            _sock_path().unlink()
        self.server.bind(str(_sock_path()))
        os.chmod(_sock_path(), 0o600)
        self.server.listen(8)
        self.server.setblocking(False)
        selector = selectors.DefaultSelector()
        selector.register(self.server, selectors.EVENT_READ)
        self._load_queue(0)
        self._refresh()
        self._persist()
        util.log_event("music", "daemon started")
        try:
            while self._running:
                events = selector.select(timeout=0.5)
                for key, _mask in events:
                    if key.fileobj is self.server:
                        try:
                            conn, _addr = self.server.accept()
                        except OSError:
                            continue
                        self._serve_client(conn)
                if self._running:
                    try:
                        self._refresh()
                    except MusicError as exc:
                        util.log_event("music", f"refresh failed: {exc}")
        finally:
            self._shutdown()
        return 0

    def _serve_client(self, conn: socket.socket) -> None:
        conn.settimeout(3.0)
        try:
            buffer = b""
            while b"\n" not in buffer and len(buffer) < 65536:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                buffer += chunk
            if not buffer.strip():
                return
            try:
                request = json.loads(buffer.split(b"\n", 1)[0].decode("utf-8"))
            except ValueError:
                reply = {"ok": False, "error": "invalid JSON request"}
            else:
                if not isinstance(request, dict):
                    reply = {"ok": False, "error": "request must be a JSON object"}
                else:
                    try:
                        reply = self.handle(request)
                    except MusicError as exc:
                        reply = {"ok": False, "error": str(exc)}
                    except Exception as exc:  # keep the daemon alive on bad input
                        reply = {"ok": False, "error": f"internal error: {exc}"}
            conn.sendall((json.dumps(reply) + "\n").encode("utf-8"))
            if request_was_quit(buffer):
                # Reply first, then leave the loop on the next iteration.
                self._running = False
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def _shutdown(self) -> None:
        self.state["running"] = False
        self.state["playing"] = False
        self._persist()
        self.stop_mpv()
        if self.server:
            try:
                self.server.close()
            except OSError:
                pass
        try:
            if _sock_path().exists():
                _sock_path().unlink()
        except OSError:
            pass
        util.log_event("music", "daemon stopped")


def request_was_quit(buffer: bytes) -> bool:
    try:
        data = json.loads(buffer.split(b"\n", 1)[0].decode("utf-8"))
        return isinstance(data, dict) and data.get("cmd") == "quit"
    except ValueError:
        return False


def format_status(reply: dict[str, Any]) -> str:
    lines = []
    if not reply.get("running", True):
        lines.append("Music player: stopped")
    else:
        lines.append("Music player: running")
    if reply.get("suspended"):
        lines.append("State: suspended for a game launch")
    elif reply.get("paused"):
        lines.append("State: paused")
    elif reply.get("playing"):
        lines.append("State: playing")
    else:
        lines.append("State: idle")
    track = reply.get("track")
    if isinstance(track, dict):
        position = track.get("position", 0)
        duration = track.get("duration", 0)
        lines.append(f"Track: {track.get('artist', '')} - {track.get('title', '')}".strip(" -"))
        lines.append(f"Position: {int(position // 60)}:{int(position % 60):02d} / {int(duration // 60)}:{int(duration % 60):02d}")
    else:
        lines.append("Track: (none)")
    playlist = reply.get("playlist_name") or reply.get("playlist", "")
    count = reply.get("playlist_count", 0)
    pos = reply.get("playlist_pos", 0)
    if count:
        lines.append(f"Playlist: {playlist} ({pos + 1}/{count})")
    else:
        lines.append(f"Playlist: {playlist} (empty; import a track with: funkstation music import <file>)")
    lines.append(f"Shuffle: {'on' if reply.get('shuffle') else 'off'}  Repeat: {reply.get('repeat', 'all')}  Volume: {reply.get('volume', '?')}%")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--daemon" in argv:
        daemon = MusicDaemon()
        try:
            return daemon.serve()
        except MusicError as exc:
            util.log_event("music", f"daemon failed: {exc}")
            print(f"funkstation music: {exc}", file=sys.stderr)
            return 1
    print("usage: python3 -m funkstation.music --daemon", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
