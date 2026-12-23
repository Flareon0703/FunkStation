"""FunkEngine entry point and game loop.

Usage:
  fs-engine --mod <dir> --home <dir> --save-dir <dir> [--song <id>] [--windowed]
  fs-engine --mod <dir> --info          (print pack information as JSON)
  fs-engine --mod <dir> --list-songs    (list songs)

The engine reads a FunkPack mod folder (pack.json, chart files, audio, cover)
and never writes inside the mod folder. Scores go to <save-dir>/scores/.
"""
from __future__ import annotations

import argparse
import array
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

try:
    import pygame
except ImportError:  # pragma: no cover - handled in main()
    pygame = None  # type: ignore[assignment]

ENGINE_ID = "funkengine"
ENGINE_VERSION = "0.1.0"
PACK_FORMAT = "funkpack"
PACK_FORMAT_VERSION = 1

WIDTH, HEIGHT = 1280, 720
COLUMNS = 4
LANE_WIDTH = 118
RECEPTOR_Y = 156
SCROLL_SPEED = 430.0  # pixels per second on a 720p canvas
HIT_WINDOW_MS = 170
JUDGEMENTS = (("SICK", 45, 350), ("GOOD", 90, 200), ("OK", 135, 100), ("BAD", 170, 50))
NOTE_COLORS = [(255, 79, 200), (45, 226, 255), (177, 75, 255), (76, 111, 255)]
JUDGEMENT_COLORS = {
    "SICK": (45, 226, 255),
    "GOOD": (177, 75, 255),
    "OK": (255, 230, 109),
    "BAD": (255, 145, 90),
    "MISS": (255, 70, 90),
}
WHITE = (244, 239, 255)
MUTED = (154, 143, 184)


class PackError(ValueError):
    """Raised when a FunkPack mod is invalid."""


# --------------------------------------------------------------------------
# Pack and chart loading (pure Python, no pygame needed)
# --------------------------------------------------------------------------

def _inside(base: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or relative.startswith("/") or "\\" in relative:
        raise PackError(f"invalid relative path: {relative!r}")
    candidate = (base / relative).resolve()
    try:
        candidate.relative_to(base.resolve())
    except ValueError as exc:
        raise PackError(f"path escapes the mod folder: {relative!r}") from exc
    return candidate


def load_pack(mod_dir: Path | str) -> dict[str, Any]:
    """Load and validate pack.json and every song entry of a FunkPack mod."""
    base = Path(mod_dir)
    pack_file = base / "pack.json"
    try:
        data = json.loads(pack_file.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise PackError("pack.json is missing") from exc
    except (OSError, ValueError) as exc:
        raise PackError(f"pack.json is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise PackError("pack.json must be a JSON object")
    if str(data.get("format", "")).lower() != PACK_FORMAT:
        raise PackError("pack.json format is not 'funkpack'")
    songs_raw = data.get("songs")
    if not isinstance(songs_raw, list) or not songs_raw:
        raise PackError("pack.json must list at least one song")
    seen: set[str] = set()
    songs: list[dict[str, Any]] = []
    for index, raw in enumerate(songs_raw):
        if not isinstance(raw, dict):
            raise PackError(f"song {index} is not an object")
        song_id = str(raw.get("id") or f"song-{index + 1}").strip()
        if not song_id or song_id in seen:
            raise PackError(f"song id is missing or duplicated: {song_id!r}")
        seen.add(song_id)
        audio_rel = str(raw.get("audio", ""))
        chart_rel = str(raw.get("chart", ""))
        audio = _inside(base, audio_rel)
        chart = _inside(base, chart_rel)
        if not audio.is_file():
            raise PackError(f"audio file not found for song {song_id}: {audio_rel}")
        if not chart.is_file():
            raise PackError(f"chart file not found for song {song_id}: {chart_rel}")
        try:
            bpm = float(raw.get("bpm", 120))
        except (TypeError, ValueError) as exc:
            raise PackError(f"invalid bpm for song {song_id}") from exc
        songs.append(
            {
                "id": song_id,
                "title": str(raw.get("title") or song_id),
                "artist": str(raw.get("artist") or data.get("creator") or "Unknown"),
                "bpm": bpm,
                "audio": audio,
                "chart": chart,
                "duration_ms": raw.get("duration_ms"),
            }
        )
    cover = None
    if data.get("cover"):
        candidate = _inside(base, str(data["cover"]))
        if candidate.is_file():
            cover = candidate
    return {
        "id": str(data.get("id") or base.name),
        "name": str(data.get("name") or base.name),
        "creator": str(data.get("creator") or "Unknown"),
        "version": str(data.get("version") or "1.0.0"),
        "description": str(data.get("description") or ""),
        "songs": songs,
        "cover": cover,
        "engine_version": str(data.get("engine_version") or ENGINE_VERSION),
    }


def load_chart(path: Path | str) -> list[dict[str, int]]:
    """Load and validate a chart JSON file. Returns notes sorted by time."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PackError(f"chart is not valid JSON: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("notes"), list):
        raise PackError("chart must contain a 'notes' list")
    notes: list[dict[str, int]] = []
    for index, raw in enumerate(data["notes"]):
        if not isinstance(raw, dict):
            raise PackError(f"note {index} is not an object")
        try:
            note_time = int(raw.get("time"))
            column = int(raw.get("column"))
            length = int(raw.get("length", 0) or 0)
        except (TypeError, ValueError) as exc:
            raise PackError(f"note {index} has an invalid time, column or length") from exc
        if note_time < 0:
            raise PackError(f"note {index} has a negative time")
        if column < 0 or column >= COLUMNS:
            raise PackError(f"note {index} has a column outside 0..{COLUMNS - 1}")
        if length < 0:
            raise PackError(f"note {index} has a negative length")
        notes.append({"time": note_time, "column": column, "length": length})
    notes.sort(key=lambda item: (item["time"], item["column"]))
    return notes


def judge_offset(delta_ms: float) -> tuple[str, int] | None:
    """Return (judgement, score) for a hit that is delta_ms away from the note."""
    distance = abs(delta_ms)
    for name, window, points in JUDGEMENTS:
        if distance <= window:
            return name, points
    return None


def rank_for(accuracy: float, misses: int) -> str:
    if misses == 0 and accuracy >= 95:
        return "S+"
    if accuracy >= 90:
        return "S"
    if accuracy >= 80:
        return "A"
    if accuracy >= 70:
        return "B"
    if accuracy >= 60:
        return "C"
    return "D"


def safe_name(text: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in text)
    return cleaned.strip("-") or "song"


# --------------------------------------------------------------------------
# pygame rendering and game
# --------------------------------------------------------------------------

def _rotate(points: list[tuple[float, float]], degrees: float) -> list[tuple[float, float]]:
    radians = math.radians(degrees)
    cos_a, sin_a = math.cos(radians), math.sin(radians)
    return [(x * cos_a + y * sin_a, -x * sin_a + y * cos_a) for x, y in points]


_ARROW_UP = [
    (0.0, -0.92),
    (0.78, -0.18),
    (0.34, -0.18),
    (0.34, 0.84),
    (-0.34, 0.84),
    (-0.34, -0.18),
    (-0.78, -0.18),
]


def arrow_polygon(cx: float, cy: float, size: float, direction: int) -> list[tuple[float, float]]:
    """Polygon points for an arrow: 0 left, 1 down, 2 up, 3 right."""
    rotation = {0: 90, 1: 180, 2: 0, 3: 270}[direction]
    half = size / 2.0
    points = _rotate(_ARROW_UP, rotation)
    return [(cx + x * half, cy + y * half) for x, y in points]


def _vgradient_rect(surface: "pygame.Surface", rect: "pygame.Rect", top: tuple[int, int, int], bottom: tuple[int, int, int]) -> None:
    height = max(1, rect.height)
    for y in range(height):
        ratio = y / (height - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * ratio) for i in range(3))
        pygame.draw.line(surface, color, (rect.x, rect.y + y), (rect.right, rect.y + y))


class Game:
    """FunkEngine game state machine: select -> play -> results."""

    def __init__(self, mod_dir: Path | str, save_dir: Path | str, *, song_id: str | None = None, windowed: bool = False):
        if pygame is None:
            raise PackError("pygame-ce is not available; install the bundled runtime")
        self.mod_dir = Path(mod_dir)
        self.pack = load_pack(self.mod_dir)
        self.save_dir = Path(save_dir)
        self.windowed = windowed
        self.songs = self.pack["songs"]
        self.song_index = 0
        if song_id:
            ids = [song["id"] for song in self.songs]
            if song_id not in ids:
                raise PackError(f"song not found in pack: {song_id}")
            self.song_index = ids.index(song_id)
        self.state = "select"
        self.running = True
        self.exit_code = 0
        self.audio_ok = False
        self.screen: "pygame.Surface | None" = None
        self.clock: "pygame.time.Clock | None" = None
        self.fonts: dict[tuple[int, bool], "pygame.font.Font"] = {}
        self.note_cache: dict[tuple[int, int], "pygame.Surface"] = {}
        self.cover_cache: dict[str, "pygame.Surface | None"] = {}
        self.pressed_at: dict[int, float] = {column: 0.0 for column in range(COLUMNS)}
        self.judgement_popup: tuple[str, float] | None = None
        self.hit_sound = None
        self.miss_sound = None
        self.chart: list[dict[str, Any]] = []
        self.miss_pointer = 0
        self.song_time_ms = 0.0
        self.song_duration_ms = 0.0
        self.song_started_mono = 0.0
        self.song_active = False
        self.score = 0
        self.combo = 0
        self.max_combo = 0
        self.counts = {"SICK": 0, "GOOD": 0, "OK": 0, "BAD": 0, "MISS": 0}
        self.life = 0.5
        self.result: dict[str, Any] | None = None
        self.result_new_best = False
        self.current_song: dict[str, Any] | None = None

    # -- setup -------------------------------------------------------------
    def init_audio(self) -> bool:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
            self.audio_ok = True
        except pygame.error:
            self.audio_ok = False
        if self.audio_ok:
            self.hit_sound = self._make_blip(880.0, 0.045, 0.22)
            self.miss_sound = self._make_blip(160.0, 0.08, 0.18)
        return self.audio_ok

    @staticmethod
    def _make_blip(freq: float, seconds: float, volume: float) -> Any:
        rate = 44100
        frames = int(rate * seconds)
        samples = array.array("h")
        for index in range(frames):
            fade = 1.0 - index / frames
            value = math.sin(2.0 * math.pi * freq * index / rate) * fade * volume
            sample = int(value * 32767)
            samples.append(sample)
            samples.append(sample)
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def init_display(self) -> None:
        pygame.display.init()
        pygame.font.init()
        if self.windowed:
            self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        else:
            # SCALED keeps the 1280x720 layout and scales it to the real desktop
            # resolution (for example 1920x1080), so the game fills the screen.
            try:
                self.screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN | pygame.SCALED)
            except pygame.error:
                try:
                    self.screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
                except pygame.error:
                    self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("FunkStation - FunkEngine")
        try:
            pygame.mouse.set_visible(False)
        except pygame.error:
            pass
        self.clock = pygame.time.Clock()
        self.init_audio()

    def font(self, size: int, bold: bool = True) -> "pygame.font.Font":
        key = (size, bold)
        if key not in self.fonts:
            candidates = [
                Path(os.environ.get("FUNKSTATION_APP", "")) / "assets" / "fonts" / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
                Path(__file__).resolve().parents[2] / "assets" / "fonts" / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
            ]
            font = None
            for candidate in candidates:
                if str(candidate) and candidate.is_file():
                    try:
                        font = pygame.font.Font(str(candidate), size)
                        break
                    except (OSError, pygame.error):
                        pass
            if font is None:
                try:
                    font = pygame.font.SysFont("dejavusans,arial", size, bold=bold)
                except Exception:
                    font = pygame.font.Font(None, size)
            self.fonts[key] = font
        return self.fonts[key]

    # -- drawing helpers ---------------------------------------------------
    def draw_text(
        self,
        text: str,
        size: int,
        color: tuple[int, int, int],
        pos: tuple[int, int],
        *,
        anchor: str = "topleft",
        glow: tuple[int, int, int] | None = None,
        bold: bool = True,
        alpha: int = 255,
    ) -> "pygame.Rect":
        assert self.screen is not None
        font = self.font(size, bold)
        base = font.render(text, True, color)
        if alpha < 255:
            base = base.convert_alpha()
            base.set_alpha(alpha)
        rect = base.get_rect(**{anchor: pos})
        if glow is not None:
            glow_surf = font.render(text, True, glow)
            glow_surf = glow_surf.convert_alpha()
            glow_surf.set_alpha(int(110 * (alpha / 255)))
            for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                self.screen.blit(glow_surf, rect.move(dx, dy))
        self.screen.blit(base, rect)
        return rect

    def draw_background(self, *, bright: bool = True) -> None:
        assert self.screen is not None
        _vgradient_rect(self.screen, pygame.Rect(0, 0, WIDTH, HEIGHT), (11, 6, 20), (27, 11, 51) if bright else (8, 5, 16))
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        # Neon glow blobs.
        for cx, cy, radius, color in (
            (140, 620, 260, (177, 75, 255, 46)),
            (1140, 110, 280, (45, 226, 255, 38)),
            (1030, 650, 220, (255, 79, 200, 34)),
        ):
            for step in range(5):
                r = int(radius * (1.0 - step * 0.17))
                alpha = int(color[3] * (0.35 + step * 0.16))
                pygame.draw.circle(overlay, (color[0], color[1], color[2], alpha), (cx, cy), r)
        # Diagonal neon streaks.
        for offset, color in ((0, (255, 79, 200, 26)), (70, (45, 226, 255, 24)), (140, (177, 75, 255, 22))):
            pygame.draw.polygon(
                overlay,
                color,
                [(offset - 100, HEIGHT), (offset + 30, HEIGHT), (offset + 430, 0), (offset + 300, 0)],
            )
        # Equaliser bars along the bottom.
        for index in range(34):
            bar_height = int(22 + 46 * abs(math.sin(index * 0.55) * math.cos(index * 0.21 + 0.7)))
            x = 28 + index * 36
            color = NOTE_COLORS[index % 4]
            pygame.draw.rect(overlay, (color[0], color[1], color[2], 20), pygame.Rect(x, HEIGHT - 22 - bar_height, 16, bar_height), border_radius=4)
        self.screen.blit(overlay, (0, 0))

    def note_surface(self, column: int, size: int = 92) -> "pygame.Surface":
        key = (column, size)
        if key not in self.note_cache:
            surf = pygame.Surface((size + 36, size + 36), pygame.SRCALPHA)
            center = (size + 36) / 2
            color = NOTE_COLORS[column]
            glow_poly = arrow_polygon(center, center, size + 12, column)
            pygame.draw.polygon(surf, (color[0], color[1], color[2], 70), glow_poly)
            pygame.draw.polygon(surf, (color[0], color[1], color[2], 36), arrow_polygon(center, center, size + 26, column))
            poly = arrow_polygon(center, center, size, column)
            pygame.draw.polygon(surf, color, poly)
            pygame.draw.polygon(surf, (255, 255, 255), poly, 5)
            lighter = tuple(min(255, int(c * 1.25)) for c in color)
            pygame.draw.polygon(surf, lighter, poly, 2)
            self.note_cache[key] = surf
        return self.note_cache[key]

    def draw_receptor(self, column: int, flash: float) -> None:
        assert self.screen is not None
        cx = WIDTH // 2 - 180 + column * 120
        color = NOTE_COLORS[column]
        poly = arrow_polygon(cx, RECEPTOR_Y, 84, column)
        pygame.draw.polygon(self.screen, (18, 10, 34), poly)
        if flash > 0:
            glow = arrow_polygon(cx, RECEPTOR_Y, 98, column)
            glow_surf = pygame.Surface((WIDTH, 60), pygame.SRCALPHA)
            bright = tuple(min(255, c + 60) for c in color)
            pygame.draw.polygon(self.screen, bright, poly)
            del glow_surf, glow
        outline = tuple(min(255, int(c * (0.75 + flash * 0.5))) for c in color)
        pygame.draw.polygon(self.screen, outline, poly, 5)

    # -- song flow ---------------------------------------------------------
    def select_song(self, index: int) -> None:
        self.song_index = index % len(self.songs)

    def start_song(self) -> None:
        song = self.songs[self.song_index]
        self.current_song = song
        notes = load_chart(song["chart"])
        self.chart = [
            {"time": note["time"], "column": note["column"], "length": note["length"], "judged": False, "hit": False}
            for note in notes
        ]
        self.miss_pointer = 0
        self.score = 0
        self.combo = 0
        self.max_combo = 0
        self.counts = {"SICK": 0, "GOOD": 0, "OK": 0, "BAD": 0, "MISS": 0}
        self.life = 0.5
        self.result = None
        self.result_new_best = False
        self.judgement_popup = None
        self.song_time_ms = 0.0
        duration_ms = 0.0
        try:
            sound = pygame.mixer.Sound(str(song["audio"]))
            duration_ms = float(sound.get_length()) * 1000.0
        except Exception:
            duration_ms = float(song.get("duration_ms") or 0.0)
        last_note = self.chart[-1]["time"] if self.chart else 0
        if song.get("duration_ms"):
            try:
                duration_ms = max(duration_ms, float(song["duration_ms"]))
            except (TypeError, ValueError):
                pass
        self.song_duration_ms = max(duration_ms, last_note + 2000.0, 3000.0)
        if self.audio_ok:
            try:
                pygame.mixer.music.load(str(song["audio"]))
                pygame.mixer.music.set_volume(0.85)
                pygame.mixer.music.play()
            except pygame.error:
                self.audio_ok = False
        self.song_started_mono = time.monotonic()
        self.song_active = True
        self.state = "play"

    def current_time_ms(self) -> float:
        if self.audio_ok:
            position = pygame.mixer.music.get_pos()
            if position is not None and position >= 0:
                return float(position)
        return (time.monotonic() - self.song_started_mono) * 1000.0

    def register_press(self, column: int) -> None:
        if self.state != "play":
            return
        now = self.song_time_ms
        self.pressed_at[column] = time.monotonic()
        best_index = -1
        best_delta = 1e9
        for index, note in enumerate(self.chart):
            if note["judged"] or note["column"] != column:
                continue
            delta = note["time"] - now
            if delta > HIT_WINDOW_MS:
                break
            if delta < -HIT_WINDOW_MS:
                continue
            if abs(delta) < abs(best_delta):
                best_delta = delta
                best_index = index
        if best_index < 0:
            return
        judged = judge_offset(best_delta)
        if not judged:
            return
        name, points = judged
        note = self.chart[best_index]
        note["judged"] = True
        note["hit"] = True
        self.counts[name] += 1
        self.score += points + min(50, self.combo * 2)
        self.combo += 1
        self.max_combo = max(self.max_combo, self.combo)
        self.life = min(1.0, self.life + 0.025)
        self.judgement_popup = (name, time.monotonic())
        if self.hit_sound is not None:
            try:
                self.hit_sound.play()
            except pygame.error:
                pass

    def update(self) -> None:
        if self.state != "play" or not self.song_active:
            return
        now = self.current_time_ms()
        self.song_time_ms = now
        while self.miss_pointer < len(self.chart):
            note = self.chart[self.miss_pointer]
            if note["time"] + HIT_WINDOW_MS >= now:
                break
            if not note["judged"]:
                note["judged"] = True
                note["hit"] = False
                self.counts["MISS"] += 1
                self.combo = 0
                self.life = max(0.0, self.life - 0.045)
                self.judgement_popup = ("MISS", time.monotonic())
                if self.miss_sound is not None:
                    try:
                        self.miss_sound.play()
                    except pygame.error:
                        pass
            self.miss_pointer += 1
        if now >= self.song_duration_ms + 250 or self.miss_pointer >= len(self.chart) and now > self.song_duration_ms:
            self.finish_song()

    def finish_song(self) -> None:
        self.song_active = False
        if self.audio_ok:
            try:
                pygame.mixer.music.stop()
            except pygame.error:
                pass
        judged_notes = self.counts["SICK"] + self.counts["GOOD"] + self.counts["OK"] + self.counts["BAD"] + self.counts["MISS"]
        possible = judged_notes * 350
        accuracy = round((self.score / possible) * 100.0, 1) if possible else 0.0
        accuracy = min(100.0, accuracy)
        total_notes = max(judged_notes, len(self.chart))
        result = {
            "song": self.current_song["id"] if self.current_song else "",
            "title": self.current_song["title"] if self.current_song else "",
            "score": self.score,
            "accuracy": accuracy,
            "max_combo": self.max_combo,
            "counts": dict(self.counts),
            "rank": rank_for(accuracy, self.counts["MISS"]),
            "total_notes": total_notes,
        }
        self.result = result
        self.result_new_best = self.save_score(result)
        self.state = "results"

    def scores_file(self, song_id: str) -> Path:
        return self.save_dir / "scores" / f"{safe_name(self.pack['id'])}-{safe_name(song_id)}.json"

    def load_best(self, song_id: str) -> dict[str, Any] | None:
        try:
            data = json.loads(self.scores_file(song_id).read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except (OSError, ValueError):
            return None

    def save_score(self, result: dict[str, Any]) -> bool:
        path = self.scores_file(result["song"])
        previous = self.load_best(result["song"])
        new_best = previous is None or int(result["score"]) > int(previous.get("score", 0))
        record = {
            "mod": self.pack["id"],
            "song": result["song"],
            "title": result["title"],
            "score": result["score"],
            "accuracy": result["accuracy"],
            "max_combo": result["max_combo"],
            "rank": result["rank"],
            "counts": result["counts"],
            "plays": int(previous.get("plays", 0)) + 1 if previous else 1,
            "last_played": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        if previous and not new_best:
            record["best"] = {k: previous.get(k) for k in ("score", "accuracy", "max_combo", "rank", "counts")}
            record["score"] = previous.get("score", record["score"])
            record["accuracy"] = previous.get("accuracy", record["accuracy"])
            record["max_combo"] = previous.get("max_combo", record["max_combo"])
            record["rank"] = previous.get("rank", record["rank"])
            record["counts"] = previous.get("counts", record["counts"])
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            pass
        return new_best

    # -- event handling ----------------------------------------------------
    def handle_key(self, key: int) -> None:
        mapping = {
            pygame.K_d: 0, pygame.K_LEFT: 0,
            pygame.K_f: 1, pygame.K_DOWN: 1,
            pygame.K_j: 2, pygame.K_UP: 2,
            pygame.K_k: 3, pygame.K_RIGHT: 3,
        }
        if self.state == "select":
            if key in (pygame.K_ESCAPE,):
                self.running = False
                self.exit_code = 0
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.start_song()
            elif key in (pygame.K_LEFT, pygame.K_a):
                self.select_song(self.song_index - 1)
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.select_song(self.song_index + 1)
            return
        if self.state == "results":
            if key == pygame.K_ESCAPE:
                self.running = False
                self.exit_code = 0
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.state = "select"
            return
        if self.state == "play":
            if key == pygame.K_ESCAPE:
                self.song_active = False
                if self.audio_ok:
                    try:
                        pygame.mixer.music.stop()
                    except pygame.error:
                        pass
                self.state = "select"
                return
            if key in mapping:
                self.register_press(mapping[key])

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                self.exit_code = 0
            elif event.type == pygame.KEYDOWN:
                self.handle_key(event.key)

    # -- screens -----------------------------------------------------------
    def load_cover(self, path: Path | None, size: int = 420) -> "pygame.Surface | None":
        if not path:
            return None
        key = f"{path}:{size}"
        if key in self.cover_cache:
            return self.cover_cache[key]
        try:
            image = pygame.image.load(str(path)).convert_alpha()
            scale = min(size / image.get_width(), size / image.get_height())
            scaled = pygame.transform.smoothscale(image, (int(image.get_width() * scale), int(image.get_height() * scale)))
        except (pygame.error, OSError):
            scaled = None
        self.cover_cache[key] = scaled
        return scaled

    def draw_select(self) -> None:
        assert self.screen is not None
        self.draw_background()
        self.draw_text("FUNKSTATION", 26, (244, 239, 255), (60, 34), glow=(177, 75, 255))
        self.draw_text("FunkEngine", 54, NOTE_COLORS[1], (56, 66), glow=(45, 226, 255))
        self.draw_text("Original open rhythm engine  -  alpha", 20, MUTED, (60, 134), bold=False)
        card = pygame.Rect(60, 190, 440, 440)
        pygame.draw.rect(self.screen, (16, 9, 30), card, border_radius=22)
        pygame.draw.rect(self.screen, NOTE_COLORS[0], card, 3, border_radius=22)
        cover = self.load_cover(self.pack.get("cover"), 400)
        if cover is not None:
            self.screen.blit(cover, cover.get_rect(center=card.center))
        else:
            for i in range(6):
                y = card.y + 40 + i * 60
                pygame.draw.rect(self.screen, NOTE_COLORS[i % 4], pygame.Rect(card.x + 40, y, 360 - i * 27, 16), border_radius=8)
            self.draw_text("NO COVER", 30, MUTED, card.center, anchor="center")

        song = self.songs[self.song_index]
        self.draw_text(self.pack["name"], 46, WHITE, (550, 190), glow=(177, 75, 255))
        self.draw_text(f"by {self.pack['creator']}  -  v{self.pack['version']}", 22, MUTED, (552, 252), bold=False)
        self.draw_text("SELECT SONG", 18, NOTE_COLORS[1], (552, 306), bold=True)
        for index, item in enumerate(self.songs[:5]):
            y = 340 + index * 40
            selected = index == self.song_index
            if selected:
                pygame.draw.rect(self.screen, (36, 20, 66), pygame.Rect(540, y - 4, 660, 36), border_radius=10)
                pygame.draw.rect(self.screen, NOTE_COLORS[0], pygame.Rect(540, y - 4, 6, 36), border_radius=3)
            color = WHITE if selected else MUTED
            self.draw_text(("> " if selected else "  ") + item["title"], 26, color, (562, y + 2), bold=selected)
            self.draw_text(f"{int(item['bpm'])} BPM", 18, MUTED if not selected else NOTE_COLORS[1], (1196, y + 8), anchor="topright", bold=False)
        if len(self.songs) > 5:
            self.draw_text(f"+{len(self.songs) - 5} more", 18, MUTED, (562, 548), bold=False)
        best = self.load_best(song["id"])
        best_text = f"Best: {best['score']} ({best.get('rank', '?')}, {best.get('max_combo', 0)} combo)" if best else "Best: no score yet"
        self.draw_text(best_text, 22, (255, 230, 109), (552, 566), glow=(255, 230, 109))
        self.draw_text(f"Artist: {song['artist']}", 20, MUTED, (552, 600), bold=False)
        if not self.audio_ok:
            self.draw_text("Audio device unavailable - running without sound", 18, (255, 145, 90), (552, 632), bold=True)
        self.draw_text("LEFT / RIGHT: choose song", 20, MUTED, (60, 662), bold=False)
        self.draw_text("ENTER: play", 20, WHITE, (420, 662), bold=False)
        self.draw_text("ESC: back to Gaming Mode", 20, MUTED, (620, 662), bold=False)

    def draw_play(self) -> None:
        assert self.screen is not None
        self.draw_background(bright=False)
        lane_rect = pygame.Rect(WIDTH // 2 - 240, 0, 480, HEIGHT)
        lane_surface = pygame.Surface((480, HEIGHT), pygame.SRCALPHA)
        lane_surface.fill((10, 6, 22, 185))
        for column in range(COLUMNS):
            x = column * 120
            color = NOTE_COLORS[column]
            if column % 2 == 0:
                pygame.draw.rect(lane_surface, (255, 255, 255, 8), pygame.Rect(x, 0, 120, HEIGHT))
            pygame.draw.line(lane_surface, (color[0], color[1], color[2], 70), (x, 0), (x, HEIGHT), 2)
        pygame.draw.line(lane_surface, (255, 79, 200, 120), (480, 0), (480, HEIGHT), 2)
        self.screen.blit(lane_surface, lane_rect.topleft)
        # Hit line.
        pygame.draw.line(self.screen, (244, 239, 255), (lane_rect.x, RECEPTOR_Y + 62), (lane_rect.right, RECEPTOR_Y + 62), 2)
        for column in range(COLUMNS):
            flash = max(0.0, 1.0 - (time.monotonic() - self.pressed_at[column]) / 0.16)
            self.draw_receptor(column, flash)
        now = self.song_time_ms
        speed = SCROLL_SPEED
        for note in self.chart:
            if note["judged"]:
                continue
            delta = note["time"] - now
            if delta > (HEIGHT - RECEPTOR_Y) / speed * 1000 + 200 or delta < -HIT_WINDOW_MS - 100:
                continue
            cx = WIDTH // 2 - 180 + note["column"] * 120
            cy = RECEPTOR_Y + (delta / 1000.0) * speed
            if note["length"] > 0 and delta > -HIT_WINDOW_MS:
                body_top = RECEPTOR_Y + ((delta + note["length"]) / 1000.0) * speed
                if body_top > cy:
                    color = NOTE_COLORS[note["column"]]
                    pygame.draw.rect(self.screen, tuple(int(c * 0.55) for c in color), pygame.Rect(cx - 16, int(cy), 32, int(min(body_top, HEIGHT + 60) - cy)), border_radius=12)
            if -70 <= cy <= HEIGHT + 70:
                surf = self.note_surface(note["column"])
                self.screen.blit(surf, surf.get_rect(center=(int(cx), int(cy))))
        # HUD
        song = self.current_song or {"title": "", "artist": ""}
        self.draw_text(song["title"], 30, WHITE, (WIDTH // 2, 26), anchor="midtop", glow=NOTE_COLORS[2])
        self.draw_text(f"Score  {self.score}", 26, (255, 230, 109), (28, 24), glow=(255, 230, 109))
        self.draw_text(f"Combo  {self.combo}", 26, NOTE_COLORS[1], (28, 58), glow=(45, 226, 255))
        accuracy = 0.0
        judged = sum(self.counts.values())
        if judged:
            accuracy = min(100.0, self.score / (judged * 350.0) * 100.0)
        self.draw_text(f"Accuracy  {accuracy:.1f}%", 22, MUTED, (WIDTH - 28, 28), anchor="topright", bold=False)
        self.draw_text(f"Misses  {self.counts['MISS']}", 22, MUTED, (WIDTH - 28, 58), anchor="topright", bold=False)
        # Life bar.
        bar = pygame.Rect(WIDTH - 28 - 260, 94, 260, 14)
        pygame.draw.rect(self.screen, (30, 18, 52), bar, border_radius=7)
        fill_color = (45, 226, 255) if self.life >= 0.35 else (255, 79, 120)
        if self.life > 0:
            pygame.draw.rect(self.screen, fill_color, pygame.Rect(bar.x, bar.y, int(bar.width * self.life), bar.height), border_radius=7)
        # Combo glow in the centre.
        if self.combo >= 3:
            self.draw_text(f"{self.combo}", 72, WHITE, (WIDTH // 2, 370), anchor="center", glow=NOTE_COLORS[0])
            self.draw_text("COMBO", 18, MUTED, (WIDTH // 2, 420), anchor="center", bold=False)
        # Judgement popup.
        if self.judgement_popup:
            name, stamp = self.judgement_popup
            age = time.monotonic() - stamp
            if age < 0.45:
                alpha = int(255 * (1.0 - age / 0.45))
                color = JUDGEMENT_COLORS.get(name, WHITE)
                self.draw_text(name, 40, color, (WIDTH // 2, 300), anchor="center", glow=color, alpha=alpha)
        # Progress bar.
        progress = min(1.0, max(0.0, self.song_time_ms / max(1.0, self.song_duration_ms)))
        pygame.draw.rect(self.screen, (24, 14, 44), pygame.Rect(0, HEIGHT - 12, WIDTH, 12))
        pygame.draw.rect(self.screen, NOTE_COLORS[0], pygame.Rect(0, HEIGHT - 12, int(WIDTH * progress), 12))
        # Key hints.
        for column, label in enumerate("DFJK"):
            self.draw_text(label, 18, NOTE_COLORS[column], (WIDTH // 2 - 180 + column * 120, HEIGHT - 38), anchor="center")
        if not self.audio_ok:
            self.draw_text("NO AUDIO DEVICE - SILENT MODE", 18, (255, 145, 90), (28, HEIGHT - 40), bold=True)
        self.draw_text("ESC: stop", 16, MUTED, (WIDTH - 20, HEIGHT - 40), anchor="topright", bold=False)

    def draw_results(self) -> None:
        assert self.screen is not None
        self.draw_background(bright=False)
        result = self.result or {}
        self.draw_text("SONG RESULTS", 24, NOTE_COLORS[1], (WIDTH // 2, 56), anchor="midtop", glow=(45, 226, 255))
        self.draw_text(result.get("title", ""), 54, WHITE, (WIDTH // 2, 96), anchor="midtop", glow=(177, 75, 255))
        panel = pygame.Rect(WIDTH // 2 - 380, 190, 760, 400)
        pygame.draw.rect(self.screen, (16, 9, 30), panel, border_radius=24)
        pygame.draw.rect(self.screen, NOTE_COLORS[0], panel, 3, border_radius=24)
        self.draw_text(str(result.get("score", 0)), 84, (255, 230, 109), (WIDTH // 2, 260), anchor="center", glow=(255, 230, 109))
        self.draw_text("SCORE", 20, MUTED, (WIDTH // 2, 320), anchor="center", bold=False)
        self.draw_text(f"Rank {result.get('rank', '?')}", 40, NOTE_COLORS[1], (WIDTH // 2 - 270, 380), anchor="midleft", glow=(45, 226, 255))
        self.draw_text(f"Accuracy {result.get('accuracy', 0)}%", 28, WHITE, (WIDTH // 2 + 20, 366), anchor="midleft")
        self.draw_text(f"Max combo {result.get('max_combo', 0)}", 28, WHITE, (WIDTH // 2 + 20, 404), anchor="midleft")
        counts = result.get("counts", {})
        y = 448
        for name in ("SICK", "GOOD", "OK", "BAD", "MISS"):
            color = JUDGEMENT_COLORS[name]
            self.draw_text(name, 26, color, (WIDTH // 2 - 270, y), bold=True)
            self.draw_text(str(counts.get(name, 0)), 26, WHITE, (WIDTH // 2 - 90, y), anchor="topright")
            y += 24
        hit = sum(int(counts.get(name, 0)) for name in ("SICK", "GOOD", "OK", "BAD"))
        self.draw_text(f"{hit} notes hit", 22, MUTED, (WIDTH // 2 + 110, 456), anchor="midleft", bold=False)
        total_notes = result.get("total_notes")
        if total_notes:
            self.draw_text(f"of {total_notes}", 22, MUTED, (WIDTH // 2 + 110, 484), anchor="midleft", bold=False)
        if self.result_new_best:
            self.draw_text("NEW BEST!", 30, (255, 79, 200), (WIDTH // 2 + 170, 556), anchor="center", glow=(255, 79, 200))
        self.draw_text("ENTER: song list", 22, WHITE, (WIDTH // 2 - 20, 640), anchor="midright")
        self.draw_text("  ESC: quit to Gaming Mode", 22, MUTED, (WIDTH // 2 + 10, 640), anchor="midleft", bold=False)

    def draw(self) -> None:
        if self.state == "select":
            self.draw_select()
        elif self.state == "play":
            self.draw_play()
        else:
            self.draw_results()

    def render_once(self) -> None:
        self.draw()
        assert self.screen is not None

    def run(self) -> int:
        self.init_display()
        if self.state == "select" and getattr(self, "_auto_song", None):
            self.start_song()
        while self.running:
            assert self.clock is not None
            self.clock.tick(60)
            self.handle_events()
            self.update()
            self.draw()
            pygame.display.flip()
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass
        return self.exit_code


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def describe_pack(mod_dir: Path | str) -> dict[str, Any]:
    pack = load_pack(mod_dir)
    return {
        "engine": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "pack": {
            "id": pack["id"],
            "name": pack["name"],
            "creator": pack["creator"],
            "version": pack["version"],
            "description": pack["description"],
        },
        "songs": [
            {"id": song["id"], "title": song["title"], "artist": song["artist"], "bpm": song["bpm"], "notes": len(load_chart(song["chart"]))}
            for song in pack["songs"]
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fs-engine", description="FunkEngine rhythm engine")
    parser.add_argument("--mod", required=True, help="mod folder (FunkPack)")
    parser.add_argument("--home", help="per-mod HOME directory")
    parser.add_argument("--save-dir", help="per-mod save directory (scores)")
    parser.add_argument("--song", help="start this song immediately")
    parser.add_argument("--windowed", action="store_true", help="run in a window instead of fullscreen")
    parser.add_argument("--info", action="store_true", help="print pack information as JSON and exit")
    parser.add_argument("--list-songs", action="store_true", help="list songs and exit")
    parser.add_argument("--version", action="store_true", help="print engine version")
    args = parser.parse_args(argv)
    if args.version:
        print(f"FunkEngine {ENGINE_VERSION}")
        return 0
    try:
        if args.info:
            print(json.dumps(describe_pack(args.mod), indent=2))
            return 0
        if args.list_songs:
            pack = load_pack(args.mod)
            for song in pack["songs"]:
                print(f"{song['id']}: {song['title']} ({int(song['bpm'])} BPM)")
            return 0
        if pygame is None:
            print("FunkEngine: pygame-ce is not installed in this runtime", file=sys.stderr)
            return 1
        save_dir = args.save_dir or (Path(args.home) / ".local" / "share" / "funkengine" if args.home else Path.cwd() / "saves")
        game = Game(args.mod, save_dir, song_id=args.song, windowed=args.windowed)
        game._auto_song = bool(args.song)
        return game.run()
    except PackError as exc:
        print(f"FunkEngine: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # keep errors readable in logs
        print(f"FunkEngine: unexpected error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
