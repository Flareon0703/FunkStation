"""FunkStation test suite (standard library unittest).

Run from the repository root:
    python -m unittest discover -s tests -v
The suite uses temporary data roots and never touches a real FunkStation
installation. Some tests exercise the bundled pygame-ce runtime with the SDL
dummy video and audio drivers.
"""
from __future__ import annotations

import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "funkstation"
sys.path.insert(0, str(APP / "lib"))
# Appended (not prepended) so a host-installed pygame can satisfy host test runs;
# on the FunkStation image the bundled vendor runtime is the only pygame.
sys.path.append(str(APP / "vendor" / "site-packages"))

from funkstation import (  # noqa: E402
    archive,
    config,
    desktop,
    engines,
    frontend,
    gamebanana,
    launcher,
    library,
    maintenance,
    music,
    themes,
    util,
)

ENV_KEYS = (
    "FUNKSTATION_ROOT",
    "FUNKSTATION_APP",
    "FUNKSTATION_ROMS",
    "FUNKSTATION_ES_CONFIG",
    "FUNKSTATION_THEMES",
    "FUNKSTATION_SPLASH",
    "FUNKSTATION_ES_SYSTEMS",
    "FUNKSTATION_NO_RESTART",
    "SDL_VIDEODRIVER",
    "SDL_AUDIODRIVER",
)


class TempEnv(unittest.TestCase):
    """Base case: isolated data root, ROM dir, ES config and theme dirs."""

    def setUp(self) -> None:
        self._saved_env = {key: os.environ.get(key) for key in ENV_KEYS}
        self._tmp = tempfile.TemporaryDirectory(prefix="fs-test-")
        self.base = Path(self._tmp.name)
        self.root = self.base / "userdata" / "funkstation"
        self.root.mkdir(parents=True)
        os.environ["FUNKSTATION_ROOT"] = str(self.root)
        os.environ["FUNKSTATION_APP"] = str(APP)
        os.environ["FUNKSTATION_ROMS"] = str(self.base / "userdata" / "roms")
        os.environ["FUNKSTATION_ES_CONFIG"] = str(self.base / "userdata" / "system" / "configs" / "emulationstation")
        os.environ["FUNKSTATION_THEMES"] = str(self.base / "userdata" / "themes")
        os.environ["FUNKSTATION_SPLASH"] = str(self.base / "userdata" / "splash")
        os.environ["FUNKSTATION_NO_RESTART"] = "1"
        os.environ.pop("FUNKSTATION_ES_SYSTEMS", None)

    def tearDown(self) -> None:
        for key, value in self._saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self._tmp.cleanup()


def make_zip(path: Path, files: dict[str, bytes | str], *, symlink: str | None = None) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            if isinstance(data, str):
                data = data.encode("utf-8")
            zf.writestr(name, data)
        if symlink:
            info = zipfile.ZipInfo(symlink, date_time=(2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(info, "/etc/passwd")
    return path


def funkpack_files(pack_id: str = "demo-pack", name: str = "Demo Pack", version: str = "1.0.0") -> dict[str, str]:
    pack = {
        "format": "funkpack",
        "format_version": 1,
        "id": pack_id,
        "name": name,
        "creator": "Test Author",
        "version": version,
        "engine_version": "0.1.0",
        "description": "Test pack description.",
        "songs": [
            {
                "id": "demo-song",
                "title": "Demo Song",
                "bpm": 120,
                "audio": "audio/demo.wav",
                "chart": "charts/demo.json",
                "duration_ms": 4000,
            }
        ],
    }
    chart = {"notes": [{"time": 1000, "column": 0, "length": 0}, {"time": 1500, "column": 1, "length": 0}]}
    return {
        "pack.json": json.dumps(pack),
        "audio/demo.wav": b"RIFF" + b"\x00" * 40,
        "charts/demo.json": json.dumps(chart),
    }


def wav_bytes() -> bytes:
    import wave

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(8000)
        handle.writeframes(b"\x00\x00" * 800)
    return buffer.getvalue()


# --------------------------------------------------------------------------
# Archive safety
# --------------------------------------------------------------------------

class ArchiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="fs-arch-")
        self.base = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_normalize_rejects_unsafe_names(self) -> None:
        for bad in ("../evil.txt", "/abs.txt", "C:/win.txt", "a\\b.txt", "a/\x00b", ""):
            with self.assertRaises(archive.ArchiveError):
                archive.normalize_member_name(bad)
        self.assertEqual(archive.normalize_member_name("dir/./sub//file.txt"), "dir/sub/file.txt")

    def test_zip_slip_and_absolute_rejected(self) -> None:
        z = make_zip(self.base / "slip.zip", {"../evil.txt": "x"})
        with self.assertRaises(archive.ArchiveError):
            archive.safe_extract_zip(z, self.base / "out")
        self.assertFalse((self.base / "evil.txt").exists())
        z = make_zip(self.base / "abs.zip", {"/tmp/evil.txt": "x"})
        with self.assertRaises(archive.ArchiveError):
            archive.safe_extract_zip(z, self.base / "out2")

    def test_symlink_rejected(self) -> None:
        z = make_zip(self.base / "link.zip", {"readme.txt": "hi"}, symlink="link")
        with self.assertRaises(archive.ArchiveError):
            archive.inspect_zip(z)

    def test_extract_sets_modes_and_reports_files(self) -> None:
        z = make_zip(self.base / "ok.zip", {"mod/a.txt": "hello", "mod/sub/b.bin": b"\x01\x02\x03"})
        result = archive.safe_extract_zip(z, self.base / "out")
        self.assertEqual(result["files"], ["mod/a.txt", "mod/sub/b.bin"])
        self.assertEqual(result["bytes"], 8)
        self.assertTrue((self.base / "out" / "mod" / "a.txt").is_file())

    def test_size_limit_enforced(self) -> None:
        z = make_zip(self.base / "big.zip", {"a.bin": b"x" * 4096})
        with self.assertRaises(archive.ArchiveError):
            archive.safe_extract_zip(z, self.base / "out", {"max_file": 100})
        with self.assertRaises(archive.ArchiveError):
            archive.safe_extract_zip(z, self.base / "out3", {"max_total": 100})

    def test_count_limit_enforced(self) -> None:
        z = make_zip(self.base / "many.zip", {f"f{i}.txt": "x" for i in range(6)})
        with self.assertRaises(archive.ArchiveError):
            archive.safe_extract_zip(z, self.base / "out", {"max_files": 3})

    def test_copy_tree_safe_rejects_symlink(self) -> None:
        src = self.base / "src"
        src.mkdir()
        (src / "file.txt").write_text("ok", encoding="utf-8")
        try:
            os.symlink(src / "file.txt", src / "link.txt")
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are not available on this host")
        with self.assertRaises(archive.ArchiveError):
            archive.copy_tree_safe(src, self.base / "dst")

    def test_strip_single_root(self) -> None:
        folder = self.base / "wrap"
        (folder / "inner").mkdir(parents=True)
        (folder / "inner" / "a.txt").write_text("a", encoding="utf-8")
        self.assertEqual(archive.strip_single_root(folder), folder / "inner")


# --------------------------------------------------------------------------
# Library
# --------------------------------------------------------------------------

class LibraryTests(TempEnv):
    def test_import_zip_records_metadata_and_frontend_files(self) -> None:
        z = make_zip(self.base / "demo.zip", funkpack_files())
        record = library.import_mod(z)
        mod_id = record["id"]
        self.assertTrue(mod_id.startswith("demo-pack-"))
        self.assertEqual(record["name"], "Demo Pack")
        self.assertEqual(record["creator"], "Test Author")
        self.assertEqual(record["version"], "1.0.0")
        self.assertEqual(record["engine"], "funkengine")
        self.assertEqual(record["format"], "funkpack")
        self.assertEqual(record["compatibility"], "untested")
        self.assertEqual(record["active_version"], "v1")
        self.assertEqual(library.get_mod(mod_id)["id"], mod_id)
        self.assertIn(mod_id, [m["id"] for m in library.list_mods()])
        token = config.roms_dir() / "fnfmods" / f"{mod_id}.funkmod"
        self.assertTrue(token.is_file())
        self.assertEqual(token.read_text(encoding="utf-8").strip(), mod_id)
        gamelist = (config.roms_dir() / "fnfmods" / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("Demo Pack", gamelist)
        self.assertIn("Compatibility: Untested", gamelist)

    def test_import_psych_engine_layout_detected_as_untested(self) -> None:
        z = make_zip(self.base / "psych.zip", {"data/levels/foo.json": "{}", "README.txt": "x"})
        record = library.import_mod(z, name="PSYCH TEST MOD")
        self.assertEqual(record["engine"], "psych-engine")
        self.assertEqual(record["format"], "psych-engine")
        self.assertEqual(record["compatibility"], "untested")
        # The external engine is not installed, so launching must refuse with a clear message.
        with self.assertRaises(launcher.LaunchError) as ctx:
            launcher.launch_mod(record["id"])
        self.assertIn("not installed", str(ctx.exception))

    def test_seed_favourites_collections_and_uninstall_keeps_saves(self) -> None:
        seeded = library.seed_builtin_mods()
        self.assertEqual(seeded, ["neon-pulse"])
        self.assertEqual(library.seed_builtin_mods(), [])
        record = library.get_mod("neon-pulse")
        self.assertEqual(record["engine"], "funkengine")
        self.assertEqual(record["source"]["type"], "builtin")
        library.set_favourite("neon-pulse", True)
        collection = library.add_to_collection("Party Mix", "neon-pulse")
        self.assertEqual(collection["id"], "party-mix")
        fav_token = config.roms_dir() / "funkfavourites" / "neon-pulse.funkfavourite"
        coll_token = config.roms_dir() / "funkcollections" / "party-mix__neon-pulse.funkcollection"
        self.assertTrue(fav_token.is_file())
        self.assertTrue(coll_token.is_file())
        self.assertEqual(coll_token.read_text(encoding="utf-8").strip(), "neon-pulse")
        save_file = config.path("saves", "neon-pulse", "home", "progress.txt")
        save_file.parent.mkdir(parents=True, exist_ok=True)
        save_file.write_text("keep me", encoding="utf-8")
        result = library.uninstall_mod("neon-pulse")
        self.assertFalse(result["removed_saves"])
        self.assertTrue(save_file.is_file())
        self.assertFalse(fav_token.exists())
        self.assertFalse(coll_token.exists())
        self.assertEqual(library.get_collection("party-mix")["mods"], [])
        self.assertEqual(library.seed_builtin_mods(), [])  # never re-seeds after uninstall

    def test_versions_verify_and_repair(self) -> None:
        z1 = make_zip(self.base / "v1.zip", funkpack_files(version="1.0.0"))
        record = library.import_mod(z1)
        mod_id = record["id"]
        z2 = make_zip(self.base / "v2.zip", funkpack_files(version="2.0.0"))
        record = library.import_mod(z2, update_of=mod_id)
        self.assertEqual(len(record["versions"]), 2)
        self.assertEqual(record["active_version"], "v2")
        self.assertEqual(record["version"], "2.0.0")
        library.select_version(mod_id, "v1")
        self.assertEqual(library.get_mod(mod_id)["active_version"], "v1")
        payload = config.path("mods", mod_id, "versions", "v1", "payload")
        (payload / "audio" / "demo.wav").write_bytes(b"corrupted")
        report = library.verify_mod(mod_id)
        self.assertFalse(report["ok"])
        self.assertEqual(report["modified"], ["audio/demo.wav"])
        repaired = library.repair_mod(mod_id)
        self.assertTrue(repaired["repaired"])
        self.assertTrue(repaired["ok"])
        self.assertTrue(library.verify_mod(mod_id)["ok"])
        (payload / "extra.txt").write_text("x", encoding="utf-8")
        self.assertEqual(library.verify_mod(mod_id)["extra"], ["extra.txt"])

    def test_edit_mod_and_search(self) -> None:
        z = make_zip(self.base / "demo.zip", funkpack_files())
        record = library.import_mod(z)
        edited = library.edit_mod(record["id"], name="Renamed Pack", description="New words", creator="Someone")
        self.assertEqual(edited["name"], "Renamed Pack")
        self.assertEqual(edited["creator"], "Someone")
        self.assertEqual(len(library.find_mods(search="renamed")), 1)
        self.assertEqual(library.find_mods(engine="funkengine")[0]["id"], record["id"])
        self.assertEqual(library.find_mods(engine="psych-engine"), [])

    def test_rejects_unsupported_archive_and_unknown_layout(self) -> None:
        bad = self.base / "mod.7z"
        bad.write_bytes(b"7z")
        with self.assertRaises(library.LibraryError):
            library.import_mod(bad)
        z = make_zip(self.base / "unknown.zip", {"random.txt": "hello"})
        record = library.import_mod(z, name="Mystery Folder")
        self.assertEqual(record["engine"], "unknown")
        self.assertEqual(record["compatibility"], "unknown")
        with self.assertRaises(launcher.LaunchError):
            launcher.launch_mod(record["id"])


# --------------------------------------------------------------------------
# Engines
# --------------------------------------------------------------------------

class EngineTests(TempEnv):
    def test_adapters_and_builtin_engine(self) -> None:
        adapters = engines.load_adapters()
        self.assertEqual(len(adapters), 7)
        self.assertIn("funkengine", adapters)
        self.assertEqual(adapters["funkengine"]["launch"]["executable"], "bin/fs-engine")
        self.assertTrue(engines.is_installed("funkengine"))
        self.assertFalse(engines.is_installed("psych-engine"))
        self.assertEqual([row["engine_id"] for row in engines.installed_engines()], ["funkengine"])
        self.assertEqual(len(engines.catalog()), 7)
        with self.assertRaises(engines.EngineError):
            engines.uninstall_engine("funkengine")
        with self.assertRaises(engines.EngineError):
            engines.install_engine_archive("funkengine", self.base / "x.zip")

    def test_install_external_engine_archive(self) -> None:
        missing = make_zip(self.base / "psych-bad.zip", {"README.txt": "no executable"})
        with self.assertRaises(engines.EngineError):
            engines.install_engine_archive("psych-engine", missing)
        good = make_zip(self.base / "psych-good.zip", {"PsychEngine": "#!/bin/sh\necho demo\n", "assets/readme.txt": "x"})
        info = engines.install_engine_archive("psych-engine", good)
        self.assertTrue(info["present"])
        self.assertTrue(engines.is_installed("psych-engine"))
        exe = engines.engine_dir("psych-engine") / "PsychEngine"
        self.assertTrue(exe.is_file())
        with self.assertRaises(engines.EngineError):
            engines.install_engine_archive("psych-engine", good)  # already installed
        z = make_zip(self.base / "psychmod.zip", {"data/levels/foo.json": "{}"})
        record = library.import_mod(z, name="Psych Test")
        self.assertEqual(record["engine"], "psych-engine")
        removed = engines.uninstall_engine("psych-engine")
        self.assertEqual(removed["engine_id"], "psych-engine")
        self.assertFalse(engines.is_installed("psych-engine"))

    def test_adapter_validation_rejects_bad_manifest(self) -> None:
        self.assertTrue(engines.validate_adapter({"engine_id": "Bad Id!"}))
        self.assertFalse(engines.validate_adapter(engines.get_adapter("funkengine")))


# --------------------------------------------------------------------------
# Themes and frontend
# --------------------------------------------------------------------------

class ThemeAndFrontendTests(TempEnv):
    def test_builtin_themes_valid(self) -> None:
        rows = themes.list_themes()
        builtin = [row for row in rows if row["builtin"]]
        self.assertGreaterEqual(len(builtin), 3)
        for row in builtin:
            self.assertTrue(row["valid"], f"{row['id']}: {row['problems']}")
        self.assertEqual(themes.active_theme(), "funkstation-neon")
        self.assertEqual(themes.get_theme("sunset-pink")["id"], "sunset-pink")

    def test_apply_theme_renders_es_theme_and_settings(self) -> None:
        result = themes.apply_theme("electric-cyan")
        self.assertEqual(result["id"], "electric-cyan")
        self.assertEqual(themes.active_theme(), "electric-cyan")
        theme_dir = config.es_themes_dir() / "funkstation"
        self.assertTrue((theme_dir / "theme.xml").is_file())
        self.assertTrue((theme_dir / "fnfmods" / "theme.xml").is_file())
        self.assertTrue((theme_dir / "art" / "logo-fnfmods.png").is_file())
        self.assertTrue((theme_dir / "fonts" / "DejaVuSans-Bold.ttf").is_file())
        self.assertTrue((config.splash_dir() / "boot-logo.png").is_file())
        settings = (config.es_config_dir() / "es_settings.cfg").read_text(encoding="utf-8")
        self.assertIn('name="ThemeSet" value="funkstation"', settings)
        self.assertIn('name="LoadEmptySystems" value="true"', settings)
        with self.assertRaises(themes.ThemeError):
            themes.apply_theme("no-such-theme")
        with self.assertRaises(themes.ThemeError):
            themes.get_theme("../escape")

    def test_invalid_theme_is_rejected(self) -> None:
        folder = self.base / "bad-theme"
        folder.mkdir()
        (folder / "theme.json").write_text(json.dumps({"name": "Bad", "palette": {"background": "red"}}), encoding="utf-8")
        self.assertTrue(themes.validate_theme(folder))
        with self.assertRaises(themes.ThemeError):
            themes.import_theme(folder, "bad-theme")
        # A valid minimal theme can be imported and listed.
        good = self.base / "my-theme"
        good.mkdir()
        palette = {
            "background": "#101020",
            "background2": "#202040",
            "primary": "#ff00ff",
            "secondary": "#00ffff",
            "pink": "#ff44aa",
            "blue": "#4488ff",
            "text": "#ffffff",
            "muted": "#aaaaaa",
            "accent": "#ffee44",
        }
        (good / "theme.json").write_text(json.dumps({"name": "My Theme", "palette": palette}), encoding="utf-8")
        imported = themes.import_theme(good, "my-theme")
        self.assertEqual(imported["id"], "my-theme")
        self.assertIn("my-theme", [row["id"] for row in themes.list_themes() if not row["builtin"]])
        themes.apply_theme("my-theme")
        self.assertEqual(themes.active_theme(), "my-theme")

    def test_systems_xml_has_exactly_six_systems_in_order(self) -> None:
        import xml.etree.ElementTree as ET

        root = ET.fromstring(frontend.build_systems_xml())
        systems = root.findall("system")
        self.assertEqual(
            [s.findtext("name") for s in systems],
            ["fnfmods", "fnfengines", "funkrecent", "funkfavourites", "funkcollections", "ports"],
        )
        self.assertEqual([s.findtext("fullname") for s in systems][-1], "Other Games")
        self.assertIsNone(systems[0].find("group"))
        self.assertIsNone(systems[1].find("group"))
        self.assertIn("es-play %ROM%", systems[0].findtext("command"))
        self.assertIn("es-engine %ROM%", systems[1].findtext("command"))
        self.assertIn(".funkmod", systems[0].findtext("extension"))
        self.assertIn("batocera-launch", systems[5].findtext("command"))
        self.assertEqual(systems[5].findtext("group"), "ports")

    def test_sync_all_gamelists_recent_favourites_and_desktop_port(self) -> None:
        library.seed_builtin_mods()
        frontend.sync_all()
        for system in frontend.CAROUSEL[:5]:
            self.assertTrue((config.roms_dir() / system / "gamelist.xml").is_file(), system)
        config_text = (config.es_config_dir() / "es_systems_custom.cfg").read_text(encoding="utf-8")
        self.assertEqual(config_text.count("<system>"), 6)
        engine_tokens = sorted(p.name for p in (config.roms_dir() / "fnfengines").glob("*.funkengine"))
        self.assertEqual(len(engine_tokens), 7)
        # Launch record -> Recently Played token sorted first.
        library.record_launch("neon-pulse", 0)
        record = library.get_mod("neon-pulse")
        self.assertEqual(record["compatibility"], "launched")
        self.assertEqual(record["play_count"], 1)
        recent = config.roms_dir() / "funkrecent" / "neon-pulse.funkrecent"
        self.assertTrue(recent.is_file())
        recent_xml = (config.roms_dir() / "funkrecent" / "gamelist.xml").read_text(encoding="utf-8")
        self.assertIn("<sortname>000 neon pulse</sortname>", recent_xml)
        # EmulationStation-side favourite toggle is adopted on the next sync.
        gamelist = config.roms_dir() / "fnfmods" / "gamelist.xml"
        text = gamelist.read_text(encoding="utf-8")
        gamelist.write_text(text.replace("<favorite>false</favorite>", "<favorite>true</favorite>", 1), encoding="utf-8")
        frontend.sync_library()
        self.assertTrue(library.get_mod("neon-pulse")["favourite"])
        self.assertTrue((config.roms_dir() / "funkfavourites" / "neon-pulse.funkfavourite").is_file())
        # Desktop Mode port appears only when the KDE rootfs is present.
        port_file = config.roms_dir() / "ports" / "Desktop Mode.sh"
        self.assertFalse(port_file.exists())
        plasma = desktop.rootfs_path() / desktop.PLASMA_BIN
        plasma.parent.mkdir(parents=True, exist_ok=True)
        plasma.write_text("#!/bin/sh\n", encoding="utf-8")
        frontend.sync_library()
        self.assertTrue(port_file.is_file())
        self.assertIn("Desktop Mode", (config.roms_dir() / "ports" / "gamelist.xml").read_text(encoding="utf-8"))
        plasma.unlink()
        frontend.sync_library()
        self.assertFalse(port_file.exists())

    def test_es_play_reads_token_and_refuses_unknown(self) -> None:
        token = config.roms_dir() / "fnfmods" / "ghost.funkmod"
        token.parent.mkdir(parents=True, exist_ok=True)
        token.write_text("ghost\n", encoding="utf-8")
        self.assertEqual(launcher.es_play(str(token)), 1)
        self.assertEqual(launcher.es_play(str(config.roms_dir() / "missing.funkmod")), 1)
        self.assertEqual(launcher.es_engine(str(self.base / "nope.funkengine")), 1)


# --------------------------------------------------------------------------
# Music library
# --------------------------------------------------------------------------

class MusicTests(TempEnv):
    def _install_builtin_track(self) -> None:
        config.ensure_layout()
        target = music.music_dir() / "library" / "neon-circuit.wav"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((APP / "builtin-music" / "neon-circuit.wav").read_bytes())

    def test_defaults_tracks_playlists_and_queue(self) -> None:
        self._install_builtin_track()
        music.ensure_defaults()
        tracks = music.list_tracks()
        self.assertEqual({track["id"] for track in tracks}, {"neon-circuit"})
        playlists = music.list_playlists()
        self.assertTrue(any(row["builtin"] for row in playlists))
        default_rows = [row for row in playlists if row["id"] == "default"]
        self.assertEqual(len(default_rows), 1)
        self.assertGreaterEqual(default_rows[0]["count"], 1)
        presets = music.preset_status()
        self.assertEqual(len(presets), 5)
        queue = music.queue_for("default")
        self.assertTrue(all(isinstance(item, str) for item in queue))
        with self.assertRaises(music.MusicError):
            music.queue_for("no-such-playlist")

    def test_import_track_playlist_management(self) -> None:
        self._install_builtin_track()
        wav = self.base / "My Song.wav"
        wav.write_bytes(wav_bytes())
        bad = self.base / "notaudio.wav"
        bad.write_bytes(b"not a wav")
        with self.assertRaises(music.MusicError):
            music.import_track(bad)
        created = music.create_playlist("Night Drive")
        self.assertEqual(created["id"], "night-drive")
        track = music.import_track(wav, title="My Song", artist="Me", playlist="night-drive")
        self.assertEqual(track["title"], "My Song")
        self.assertTrue((music.music_dir() / track["file"]).is_file())
        self.assertIn(track["id"], music.queue_for("night-drive"))
        music.remove_from_playlist("night-drive", track["id"])
        self.assertEqual(music.queue_for("night-drive"), [])
        music.add_to_playlist("night-drive", track["id"])
        self.assertEqual(music.queue_for("night-drive"), [track["id"]])
        music.delete_playlist("night-drive")
        with self.assertRaises(music.MusicError):
            music.queue_for("night-drive")
        # Same track imported twice does not duplicate the file entry.
        again = music.import_track(wav, title="My Song", artist="Me")
        self.assertEqual(again["id"], track["id"])
        self.assertEqual(len([t for t in music.list_tracks() if t["id"] == track["id"]]), 1)

    def test_status_without_daemon(self) -> None:
        self._install_builtin_track()
        music.ensure_defaults()
        status = music.status()
        self.assertIn("running", status)
        self.assertFalse(status["running"])
        text = music.format_status({"ok": True, "running": True, "state": "play", "track": {"title": "T", "artist": "A"}, "volume": 70, "shuffle": False, "repeat": "all", "playlist": "default", "queue": ["a", "b"], "index": 0})
        self.assertIn("T", text)


# --------------------------------------------------------------------------
# GameBanana client with a fake transport
# --------------------------------------------------------------------------

class GameBananaTests(unittest.TestCase):
    def _client(self, handler):
        calls = []

        def transport(url: str, headers: dict[str, str], timeout: float) -> bytes:
            calls.append(url)
            return json.dumps(handler(url)).encode("utf-8")

        client = gamebanana.GameBananaClient(min_interval=0, transport=transport)
        return client, calls

    def test_browse_search_and_profile_mapping(self) -> None:
        record = {
            "_idRow": 1234,
            "_sName": "Test Mod",
            "_sVersion": "2.0",
            "_sProfileUrl": "https://gamebanana.com/mods/1234",
            "_bHasFiles": True,
            "_aSubmitter": {"_sName": "Maker"},
            "_aPreviewMedia": {"_aImages": [{"_sBaseUrl": "https://images.gamebanana.com/img/ss/mods", "_sFile": "a.jpg"}]},
        }
        profile = dict(record)
        profile.update(
            {
                "_sText": "<p>Hello <b>world</b></p><br>Line two",
                "_aCategory": {"_sName": "Executables"},
                "_sLicense": "CC-BY",
                "_nDownloadCount": 500,
                "_aFiles": [
                    {
                        "_idRow": 9,
                        "_sFile": "testmod.zip",
                        "_nFilesize": 2048,
                        "_sDownloadUrl": "https://gamebanana.com/dl/9",
                        "_sMd5Checksum": "ABCDEF",
                        "_sAnalysisResult": "clean",
                    },
                    {"_idRow": 10, "_sFile": "bad.exe", "_sDownloadUrl": "http://insecure.example/x"},
                ],
            }
        )

        def handler(url: str):
            if "Subfeed" in url:
                return {"_aRecords": [record], "_aMetadata": {"_nRecordCount": 42, "_nPerpage": 15}}
            if "Search/Results" in url:
                return {"_aRecords": [record, {"_sModelName": "Game", "_idRow": 1}], "_aMetadata": {"_nRecordCount": 1}}
            if "ProfilePage" in url:
                return profile
            raise AssertionError(url)

        client, calls = self._client(handler)
        browse = client.browse()
        self.assertEqual(browse["total"], 42)
        self.assertEqual(browse["mods"][0]["name"], "Test Mod")
        self.assertEqual(browse["mods"][0]["creator"], "Maker")
        self.assertEqual(browse["mods"][0]["thumbnail"], "https://images.gamebanana.com/img/ss/mods/a.jpg")
        self.assertIn("_sSort=default", calls[0])
        search = client.search("test")
        self.assertEqual(search["total"], 1)
        self.assertEqual(len(search["mods"]), 1)
        self.assertEqual(search["mods"][0]["id"], 1234)
        info = client.mod_info(1234)
        self.assertEqual(info["description"], "Hello world\n\nLine two")
        self.assertEqual(info["category"], "Executables")
        self.assertEqual(len(info["files"]), 1)  # insecure URL dropped
        self.assertEqual(info["files"][0]["md5"], "abcdef")
        with self.assertRaises(gamebanana.GameBananaError):
            client.download_file({"download_url": "https://evil.example/x.zip", "name": "x.zip"}, self.base_dir())

    def base_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="fs-gb-")
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def test_errors_and_html(self) -> None:
        def handler(url: str):
            if "ProfilePage" in url:
                return {"_sName": "Hidden", "_bIsPrivate": True}
            if "Subfeed" in url:
                return {"unexpected": True}
            return {"_aRecords": [], "_aMetadata": {"_nRecordCount": 0}}

        client, _ = self._client(handler)
        with self.assertRaises(gamebanana.GameBananaError):
            client.mod_info(5)
        with self.assertRaises(gamebanana.GameBananaError):
            client.browse()
        with self.assertRaises(gamebanana.GameBananaError):
            client.search("   ")
        self.assertEqual(gamebanana.html_to_text("<p>a &amp; b</p><br>c"), "a & b\n\nc")
        self.assertEqual(gamebanana.html_to_text(None), "")


# --------------------------------------------------------------------------
# Maintenance: backup, restore, recover, selfcheck, diagnostics
# --------------------------------------------------------------------------

class MaintenanceTests(TempEnv):
    def test_backup_restore_recover_and_diagnostics(self) -> None:
        library.seed_builtin_mods()
        frontend.sync_all()
        themes.apply_theme("sunset-pink")
        backup = maintenance.create_backup(full=True)
        self.assertTrue(Path(backup["path"]).is_file())
        self.assertGreater(backup["files"], 0)
        listed = maintenance.list_backups()
        self.assertEqual(listed[0]["name"], backup["name"])
        themes.apply_theme("funkstation-neon")
        self.assertEqual(themes.active_theme(), "funkstation-neon")
        result = maintenance.restore_backup(backup["name"])
        self.assertGreater(result["restored_files"], 0)
        self.assertEqual(themes.active_theme(), "sunset-pink")
        self.assertTrue(Path(maintenance.list_backups()[0]["name"]).name.startswith("funkstation-backup-"))
        with self.assertRaises(ValueError):
            maintenance.restore_backup("../escape.tar.gz")
        with self.assertRaises(ValueError):
            maintenance.restore_backup("missing.tar.gz")
        report = maintenance.recover()
        self.assertIn("ok", report)
        self.assertTrue(any("theme re-applied" in action for action in report["actions"]))
        self.assertTrue(library.get_mod("neon-pulse"))
        diag = maintenance.diagnostics_text()
        self.assertIn("FunkStation diagnostics", diag)
        self.assertIn("Mods installed: 1", diag)
        check = maintenance.selfcheck()
        self.assertIn("checked", check)
        self.assertIn("mods", check)
        self.assertEqual(check["adapters"], 7)
        self.assertTrue(check["mods"][0]["ok"])


# --------------------------------------------------------------------------
# FunkEngine (built-in rhythm engine)
# --------------------------------------------------------------------------

class FunkEngineTests(TempEnv):
    def test_helpers(self) -> None:
        from funkengine import main as engine

        pack = engine.load_pack(APP / "builtin-mods" / "neon-pulse")
        self.assertEqual(pack["id"], "neon-pulse")
        self.assertEqual(len(pack["songs"]), 2)
        notes = engine.load_chart(pack["songs"][0]["chart"])
        self.assertGreater(len(notes), 10)
        self.assertTrue(all(0 <= note["column"] < 4 for note in notes))
        self.assertEqual(engine.judge_offset(0), ("SICK", 350))
        self.assertEqual(engine.judge_offset(-45), ("SICK", 350))
        self.assertEqual(engine.judge_offset(60), ("GOOD", 200))
        self.assertEqual(engine.judge_offset(-100), ("OK", 100))
        self.assertEqual(engine.judge_offset(150), ("BAD", 50))
        self.assertIsNone(engine.judge_offset(171))
        self.assertEqual(engine.rank_for(100.0, 0), "S+")
        self.assertEqual(engine.rank_for(97.0, 0), "S+")
        self.assertEqual(engine.rank_for(92.0, 1), "S")
        self.assertEqual(engine.rank_for(40.0, 12), "D")

    def test_load_pack_rejects_escapes(self) -> None:
        from funkengine import main as engine

        folder = self.base / "badpack"
        folder.mkdir()
        pack = {
            "format": "funkpack",
            "id": "bad",
            "name": "Bad",
            "songs": [{"id": "s", "title": "S", "audio": "../escape.wav", "chart": "chart.json"}],
        }
        (folder / "pack.json").write_text(json.dumps(pack), encoding="utf-8")
        with self.assertRaises(engine.PackError):
            engine.load_pack(folder)

    def test_headless_full_playthrough(self) -> None:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        from funkengine import main as engine

        save_dir = self.base / "saves"
        game = engine.Game(APP / "builtin-mods" / "neon-pulse", save_dir, song_id="neon-pulse")
        self.assertEqual(game.state, "select")
        self.assertEqual(game.songs[game.song_index]["id"], "neon-pulse")
        game.start_song()
        self.assertEqual(game.state, "play")
        total = len(game.chart)
        self.assertGreater(total, 0)
        clock = {"now": 0.0}
        game.current_time_ms = lambda: clock["now"]  # deterministic clock for tests
        for note in game.chart:
            clock["now"] = float(note["time"])
            game.update()
            game.register_press(note["column"])
        self.assertEqual(game.counts["SICK"], total)
        self.assertEqual(game.counts["MISS"], 0)
        self.assertEqual(game.combo, total)
        self.assertEqual(game.max_combo, total)
        clock["now"] = game.song_duration_ms + 1000.0
        game.update()
        self.assertEqual(game.state, "results")
        self.assertIsNotNone(game.result)
        self.assertEqual(game.result["accuracy"], 100.0)
        self.assertEqual(game.result["total_notes"], total)
        self.assertTrue(game.result_new_best)
        self.assertTrue(game.scores_file("neon-pulse").is_file())
        best = game.load_best("neon-pulse")
        self.assertEqual(best["score"], game.result["score"])
        # A second, worse run is not a new best.
        game.start_song()
        clock["now"] = game.song_duration_ms + 1000.0
        game.update()
        self.assertEqual(game.state, "results")
        self.assertEqual(game.counts["MISS"], total)
        self.assertFalse(game.result_new_best)

    def test_misses_and_partial_hits(self) -> None:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        from funkengine import main as engine

        game = engine.Game(APP / "builtin-mods" / "neon-pulse", self.base / "s2", song_id="neon-pulse-hard")
        game.start_song()
        clock = {"now": 0.0}
        game.current_time_ms = lambda: clock["now"]
        first = game.chart[0]
        clock["now"] = float(first["time"])
        game.update()
        game.register_press(first["column"])  # SICK
        clock["now"] = game.song_duration_ms + 1000.0
        game.update()
        self.assertEqual(game.counts["SICK"], 1)
        self.assertEqual(game.counts["MISS"], len(game.chart) - 1)
        self.assertEqual(game.combo, 0)
        self.assertEqual(game.state, "results")
        self.assertLess(game.result["accuracy"], 100.0)


# --------------------------------------------------------------------------
# Command line interface
# --------------------------------------------------------------------------

class CliTests(TempEnv):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join([str(APP / "lib"), str(APP / "vendor" / "site-packages")])
        return subprocess.run(
            [sys.executable, "-m", "funkstation.cli", *args],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def test_first_run_status_and_listings(self) -> None:
        first = self._run("first-run")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("first-run complete", first.stdout)
        status = self._run("status")
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertIn("FunkStation 0.1.0-alpha", status.stdout)
        self.assertIn("Mods: 1", status.stdout)
        self.assertIn("funkengine", status.stdout)
        mods = self._run("mods", "list")
        self.assertEqual(mods.returncode, 0, mods.stderr)
        self.assertIn("neon-pulse", mods.stdout)
        info = self._run("mods", "info", "neon-pulse")
        self.assertEqual(info.returncode, 0, info.stderr)
        self.assertIn("Neon Pulse", info.stdout)
        self.assertIn("funkengine", info.stdout)
        engines_list = self._run("engines", "list")
        self.assertIn("funkengine", engines_list.stdout)
        adapters = self._run("engines", "adapters")
        self.assertEqual(adapters.returncode, 0, adapters.stderr)
        self.assertIn("psych-engine", adapters.stdout)
        theme_list = self._run("themes", "list")
        self.assertEqual(theme_list.returncode, 0, theme_list.stderr)
        self.assertIn("* funkstation-neon", theme_list.stdout)
        verify = self._run("mods", "verify", "neon-pulse")
        self.assertEqual(verify.returncode, 0, verify.stderr)
        doctor = self._run("doctor")
        self.assertEqual(doctor.returncode, 0, doctor.stderr)
        self.assertIn("FunkStation diagnostics", doctor.stdout)
        sync = self._run("sync")
        self.assertEqual(sync.returncode, 0, sync.stderr)
        self.assertIn("synchronised", sync.stdout)

    def test_mod_lifecycle_commands(self) -> None:
        self.assertEqual(self._run("first-run").returncode, 0)
        fav = self._run("mods", "favourite", "neon-pulse")
        self.assertEqual(fav.returncode, 0, fav.stderr)
        self.assertIn("favourite = yes", fav.stdout)
        coll = self._run("collections", "create", "Speedrun")
        self.assertEqual(coll.returncode, 0, coll.stderr)
        add = self._run("collections", "add", "speedrun", "neon-pulse")
        self.assertEqual(add.returncode, 0, add.stderr)
        show = self._run("collections", "show", "speedrun")
        self.assertIn("neon-pulse", show.stdout)
        versions = self._run("versions", "neon-pulse")
        self.assertIn("v1", versions.stdout)
        bad = self._run("mods", "info", "does-not-exist")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("not found", bad.stderr)
        backup = self._run("backup", "create")
        self.assertEqual(backup.returncode, 0, backup.stderr)
        listed = self._run("backup", "list")
        self.assertIn("funkstation-backup-", listed.stdout)


if __name__ == "__main__":
    unittest.main()
