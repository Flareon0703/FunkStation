"""EmulationStation frontend integration for FunkStation.

Generates the Batocera/EmulationStation configuration that turns the library
into the six-entry FunkStation carousel:

    FNF Mods, FNF Engines, Recently Played, Favourites, Collections, Other Games

The generator writes:
  * <es_config>/es_systems_custom.cfg   (six systems, Other Games = Batocera ports)
  * <es_config>/es_settings.cfg         (ThemeSet + LoadEmptySystems, merged)
  * <roms>/<system>/<token> files and gamelist.xml for each system
  * <es_themes>/funkstation/            (rendered data-only theme)
"""
from __future__ import annotations

import datetime as _dt
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from . import config, engines, library, themes, util

ROM_SYSTEMS = ("fnfmods", "fnfengines", "funkrecent", "funkfavourites", "funkcollections")
CAROUSEL = ROM_SYSTEMS + ("ports",)
SYSTEM_TITLES = {
    "fnfmods": "FNF Mods",
    "fnfengines": "FNF Engines",
    "funkrecent": "Recently Played",
    "funkfavourites": "Favourites",
    "funkcollections": "Collections",
    "ports": "Other Games",
}
TOKEN_EXT = {
    "fnfmods": ".funkmod",
    "fnfengines": ".funkengine",
    "funkrecent": ".funkrecent",
    "funkfavourites": ".funkfavourite",
    "funkcollections": ".funkcollection",
}
ES_THEME_ID = "funkstation"
ES_DATE_FORMAT = "%Y%m%dT%H%M%S"
FALLBACK_PORTS_XML = """  <system>
        <fullname>Ports</fullname>
        <name>ports</name>
        <manufacturer>Ports</manufacturer>
        <release>None</release>
        <hardware>port</hardware>
        <path>/userdata/roms/ports</path>
        <extension>.sh .squashfs</extension>
        <command>batocera-launch %CONTROLLERSCONFIG% -system %SYSTEM% -rom %ROM% -gameinfoxml %GAMEINFOXML% -systemname %SYSTEMNAME%</command>
        <platform>pc</platform>
        <theme>ports</theme>
        <group>ports</group>
        <emulators>
            <emulator name="sh">
                <cores>
                    <core default="true">sh</core>
                </cores>
            </emulator>
        </emulators>
  </system>
"""

_sync_lock = False


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _es_colour(value: str, alpha: str | None = None) -> str:
    raw = value.lstrip("#").lower()
    return raw + (alpha.lower() if alpha else "")


def _es_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = _dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(_dt.timezone.utc).replace(tzinfo=None)
    return parsed.strftime(ES_DATE_FORMAT)


def _human_date(value: str | None) -> str:
    if not value:
        return "Never"
    try:
        parsed = _dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return str(value)
    return parsed.astimezone(_dt.timezone.utc).strftime("%d %b %Y %H:%M UTC")


def _compat_label(record: dict[str, Any]) -> str:
    raw = str(record.get("compatibility") or "unknown")
    detail = str(record.get("compatibility_detail") or "").strip()
    labels = {
        "compatible": "Compatible (launched successfully)",
        "runs": "Compatible (launched successfully)",
        "works": "Compatible (launched successfully)",
        "tested": "Compatible (launched successfully)",
        "untested": "Untested (not launched yet)",
        "unknown": "Unknown engine",
        "incompatible": "Incompatible",
        "failed": "Failed to launch",
        "broken": "Failed to launch",
    }
    label = labels.get(raw.lower(), raw.replace("_", " ").capitalize())
    if detail and detail.lower() not in label.lower():
        label = f"{label} - {detail}"
    return label


def _active_version(record: dict[str, Any]) -> dict[str, Any] | None:
    active = record.get("active_version")
    for version in record.get("versions", []) or []:
        if isinstance(version, dict) and version.get("id") == active:
            return version
    return None


def _cover_path(record: dict[str, Any]) -> str:
    artwork = record.get("artwork") or {}
    rel = artwork.get("cover")
    if rel:
        candidate = config.path(*str(rel).split("/"))
        if candidate.is_file():
            return str(candidate)
    default = config.app_dir() / "assets" / "default-cover.png"
    return str(default)


# --------------------------------------------------------------------------
# EmulationStation system list
# --------------------------------------------------------------------------

def _source_systems_file() -> Path | None:
    env = os.environ.get("FUNKSTATION_ES_SYSTEMS")
    if env and Path(env).is_file():
        return Path(env)
    for candidate in (
        Path("/usr/share/emulationstation/es_systems.cfg"),
        config.es_config_dir() / "es_systems.cfg",
        config.app_dir() / "frontend" / "es_systems_base.cfg",
    ):
        if candidate.is_file():
            return candidate
    return None


def _ports_system_xml() -> ET.Element:
    source = _source_systems_file()
    if source is not None:
        try:
            root = ET.parse(source).getroot()
            for node in root.findall("system"):
                name = (node.findtext("name") or "").strip()
                if name == "ports":
                    return node
        except (ET.ParseError, OSError):
            pass
    wrapper = ET.fromstring(f"<systemList>{FALLBACK_PORTS_XML}</systemList>")
    node = wrapper.find("system")
    assert node is not None
    return node


def _rom_path(system: str) -> str:
    return str((config.roms_dir() / system).resolve())


def build_systems_xml() -> str:
    """Return the six-system es_systems_custom.cfg document."""
    app = config.app_dir()
    cli = app / "bin" / "funkstation"
    cli_text = str(cli) if cli.exists() else f'python3 -m funkstation.cli'
    command_mod = f"{cli_text} es-play %ROM%"
    command_engine = f"{cli_text} es-engine %ROM%"
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<systemList>"]
    for system in ROM_SYSTEMS:
        command = command_engine if system == "fnfengines" else command_mod
        ext = TOKEN_EXT[system]
        hardware = "port" if system != "fnfengines" else "engine"
        lines.append(
            f"""  <system>
    <fullname>{SYSTEM_TITLES[system]}</fullname>
    <name>{system}</name>
    <manufacturer>FunkStation</manufacturer>
    <release>2026</release>
    <hardware>{hardware}</hardware>
    <path>{escape(_rom_path(system))}</path>
    <extension>{ext} {ext.upper()}</extension>
    <command>{escape(command)}</command>
    <platform>pc</platform>
    <theme>{system}</theme>
    <emulators>
      <emulator name="funkstation">
        <cores>
          <core default="true">funkstation</core>
        </cores>
      </emulator>
    </emulators>
  </system>"""
        )
    # Other Games: Batocera's own ports system (runs .sh and .squashfs ports).
    ports = _ports_system_xml()
    fullname = ports.find("fullname")
    if fullname is None:
        fullname = ET.SubElement(ports, "fullname")
    fullname.text = SYSTEM_TITLES["ports"]
    ports_xml = ET.tostring(ports, encoding="unicode")
    lines.append(ports_xml)
    lines.append("</systemList>")
    return "\n".join(lines) + "\n"


def _update_es_settings() -> None:
    """Set ThemeSet + LoadEmptySystems in es_settings.cfg without losing other keys."""
    folder = config.es_config_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "es_settings.cfg"
    root: ET.Element | None = None
    if path.is_file():
        try:
            parsed = ET.parse(path).getroot()
            if parsed.tag == "config":
                root = parsed
        except (ET.ParseError, OSError):
            root = None
    if root is None:
        root = ET.Element("config")
    wanted = {
        "ThemeSet": ("string", ES_THEME_ID),
        "LoadEmptySystems": ("bool", "true"),
        # Batocera adds its own auto/custom collection systems to the carousel
        # when these keys are unset. Clear them so the carousel holds exactly
        # the six FunkStation entries.
        "CollectionSystemsAuto": ("string", ""),
        "CollectionSystemsCustom": ("string", ""),
    }
    for name, (kind, value) in wanted.items():
        found = None
        for node in root.findall(kind):
            if node.get("name") == name:
                found = node
                break
        if found is None:
            found = ET.SubElement(root, kind)
            found.set("name", name)
        found.set("value", value)
    xml = ET.tostring(root, encoding="unicode")
    _write_text(path, '<?xml version="1.0"?>\n' + xml + "\n")


# --------------------------------------------------------------------------
# Library -> token files, gamelists
# --------------------------------------------------------------------------

def _entry(
    token: str,
    name: str,
    desc: str,
    image: str,
    *,
    developer: str = "",
    publisher: str = "",
    genre: str = "",
    playcount: int = 0,
    lastplayed: str | None = None,
    favourite: bool = False,
    sortname: str | None = None,
) -> dict[str, Any]:
    return {
        "path": f"./{token}",
        "token": token,
        "name": name,
        "desc": desc,
        "image": image,
        "developer": developer,
        "publisher": publisher,
        "genre": genre,
        "playcount": int(playcount or 0),
        "lastplayed": lastplayed,
        "favourite": bool(favourite),
        "sortname": sortname if sortname is not None else name.lower(),
    }


def _gamelist_xml(entries: list[dict[str, Any]]) -> str:
    lines = ['<?xml version="1.0"?>', "<gameList>"]
    for item in entries:
        lines.append("  <game>")
        lines.append(f"    <path>{escape(item['path'])}</path>")
        lines.append(f"    <name>{escape(item['name'])}</name>")
        lines.append(f"    <desc>{escape(item['desc'])}</desc>")
        lines.append(f"    <image>{escape(item['image'])}</image>")
        lines.append(f"    <thumbnail>{escape(item['image'])}</thumbnail>")
        if item.get("developer"):
            lines.append(f"    <developer>{escape(str(item['developer']))}</developer>")
        if item.get("publisher"):
            lines.append(f"    <publisher>{escape(str(item['publisher']))}</publisher>")
        if item.get("genre"):
            lines.append(f"    <genre>{escape(str(item['genre']))}</genre>")
        lines.append("    <players>1</players>")
        lines.append("    <releasedate>20260101T000000</releasedate>")
        lines.append(f"    <playcount>{int(item.get('playcount') or 0)}</playcount>")
        if item.get("lastplayed"):
            lines.append(f"    <lastplayed>{escape(str(item['lastplayed']))}</lastplayed>")
        lines.append(f"    <favorite>{'true' if item.get('favourite') else 'false'}</favorite>")
        lines.append("    <hidden>false</hidden>")
        lines.append(f"    <sortname>{escape(str(item['sortname']))}</sortname>")
        lines.append("  </game>")
    lines.append("</gameList>")
    return "\n".join(lines) + "\n"


def _engine_icon(engine_id: str) -> str:
    candidate = config.app_dir() / "assets" / "engines" / f"{engine_id}.png"
    if candidate.is_file():
        return str(candidate)
    return str(config.app_dir() / "assets" / "default-cover.png")


def _mod_entry(record: dict[str, Any], *, prefix: str = "", sort_prefix: str = "") -> dict[str, Any]:
    version = _active_version(record)
    adapter = engines.load_adapters().get(str(record.get("engine") or ""), {})
    engine_name = str(adapter.get("display_name") or record.get("engine") or "Unknown")
    engine_version = str(record.get("engine_version") or adapter.get("engine_version") or "").strip()
    version_label = str((version or {}).get("label") or record.get("version") or "unknown")
    fmt = str((version or {}).get("format") or record.get("format") or "unknown")
    lines = [str(record.get("description") or "No description provided.").strip(), ""]
    lines.append(f"Creator: {record.get('creator') or 'Unknown'}")
    lines.append(f"Version: {record.get('version') or version_label}")
    lines.append(f"Installed version: {version_label}")
    lines.append(f"Engine: {engine_name}" + (f" {engine_version}" if engine_version else ""))
    lines.append(f"Format: {fmt}")
    lines.append(f"Compatibility: {_compat_label(record)}")
    lines.append(f"Last played: {_human_date(record.get('last_played'))}")
    if record.get("favourite"):
        lines.append("Favourite: yes")
    name = f"{prefix}{record.get('name') or record.get('id')}"
    return _entry(
        f"{record['id']}{TOKEN_EXT['fnfmods']}",
        name,
        "\n".join(lines),
        _cover_path(record),
        developer=str(record.get("creator") or ""),
        publisher=(engine_name + (f" {engine_version}" if engine_version else "")).strip(),
        genre=fmt,
        playcount=int(record.get("play_count") or 0),
        lastplayed=_es_date(record.get("last_played")),
        favourite=bool(record.get("favourite")),
        sortname=(sort_prefix + str(record.get("name") or record["id"]).lower()),
    )


def _engine_entries() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in engines.catalog():
        adapter = item["adapter"]
        engine_id = str(adapter["engine_id"])
        info = item.get("install")
        demo = adapter.get("demo") or {}
        if info and info.get("builtin"):
            status = "Installed (bundled with FunkStation; verified in the test VM)"
        elif info and info.get("present", True):
            status = "Installed from a user-supplied archive (not verified)"
        else:
            status = "Adapter only - engine is not installed"
        lines = [
            str(adapter.get("description") or "").strip(),
            "",
            f"Status: {status}",
            f"Engine ID: {engine_id}",
            f"Version: {adapter.get('engine_version')}",
            f"Architecture: {', '.join(map(str, adapter.get('supported_arch', [])))}",
            f"Dependencies: {', '.join(map(str, adapter.get('dependencies', [])))}",
            f"Supported mod formats: {', '.join(map(str, adapter.get('mod_formats', [])))}",
            f"Launch command: {adapter.get('launch', {}).get('executable', '')} "
            + " ".join(str(a) for a in adapter.get("launch", {}).get("args", [])),
            f"Save locations: {', '.join(map(str, adapter.get('save_locations', [])))}",
            f"Configuration locations: {', '.join(map(str, adapter.get('config_locations', [])))}",
            "Known limitations: " + "; ".join(map(str, adapter.get("known_limitations", []))),
        ]
        if demo.get("mod_id"):
            lines.append("Launching this entry starts the bundled demo mod.")
        elif not (info and info.get("present", True)):
            lines.append(
                "Install the engine from your own official archive: "
                f"funkstation engines install {engine_id} <archive>"
            )
        provenance = adapter.get("provenance") or {}
        rows.append(
            _entry(
                f"{engine_id}{TOKEN_EXT['fnfengines']}",
                f"{adapter.get('display_name')} {adapter.get('engine_version')}",
                "\n".join(lines),
                _engine_icon(engine_id),
                developer=str(provenance.get("author") or "Community"),
                publisher=str(adapter.get("support_status") or ""),
                genre="FNF Engine",
                sortname=str(adapter.get("display_name") or engine_id).lower(),
            )
        )
    return rows


def _system_tokens(system: str) -> Path:
    return config.roms_dir() / system


def _write_system(system: str, entries: list[dict[str, Any]], tokens: dict[str, str]) -> None:
    folder = _system_tokens(system)
    folder.mkdir(parents=True, exist_ok=True)
    ext = TOKEN_EXT[system]
    wanted_tokens: set[str] = set()
    for token, content in tokens.items():
        _write_text(folder / token, content + "\n")
        wanted_tokens.add(token)
    # Remove stale tokens from previous syncs only (never unrelated files).
    for child in folder.iterdir():
        if child.is_file() and child.suffix.lower() == ext.lower() and child.name not in wanted_tokens:
            try:
                child.unlink()
            except OSError:
                pass
    _write_text(folder / "gamelist.xml", _gamelist_xml(entries))


def _merge_es_favourites() -> None:
    """Adopt favourite toggles the user made in EmulationStation's gamelist."""
    gamelist = config.roms_dir() / "fnfmods" / "gamelist.xml"
    state_file = config.path("settings", "es-sync.json")
    state = util.load_json(state_file, {})
    if not isinstance(state, dict):
        state = {}
    last_written = state.get("favourites") if isinstance(state.get("favourites"), dict) else {}
    if not gamelist.is_file():
        return
    try:
        root = ET.parse(gamelist).getroot()
    except (ET.ParseError, OSError):
        return
    current: dict[str, bool] = {}
    for game in root.findall("game"):
        rel = (game.findtext("path") or "").strip()
        name = Path(rel).name
        if not name.lower().endswith(TOKEN_EXT["fnfmods"]):
            continue
        mod_id = name[: -len(TOKEN_EXT["fnfmods"])]
        current[mod_id] = (game.findtext("favorite") or "").strip().lower() == "true"
    for mod_id, value in current.items():
        if mod_id in last_written and bool(last_written[mod_id]) != value:
            try:
                library.set_favourite(mod_id, value)
                util.log_event("frontend", f"adopted EmulationStation favourite for {mod_id}: {value}")
            except Exception as exc:
                util.log_event("frontend", f"could not merge favourite for {mod_id}: {exc}")


def sync_library() -> dict[str, Any]:
    """Regenerate ES system list, tokens, gamelists and Desktop Mode port entry."""
    global _sync_lock
    if _sync_lock:
        return {"skipped": True}
    _sync_lock = True
    try:
        config.ensure_layout()
        _merge_es_favourites()
        mods = library.list_mods()
        by_id = {str(m["id"]): m for m in mods}

        # FNF Mods
        fnf_entries = [_mod_entry(m) for m in mods]
        _write_system("fnfmods", fnf_entries, {f"{m['id']}{TOKEN_EXT['fnfmods']}": str(m["id"]) for m in mods})

        # FNF Engines
        engine_entries = _engine_entries()
        engine_tokens = {e["token"]: e["token"][: -len(TOKEN_EXT["fnfengines"])] for e in engine_entries}
        _write_system("fnfengines", engine_entries, engine_tokens)

        # Recently Played (newest first, max 12)
        recent = [m for m in mods if m.get("last_played")]
        recent.sort(key=lambda m: str(m.get("last_played")), reverse=True)
        recent = recent[:12]
        recent_entries = [
            _mod_entry(m, sort_prefix=f"{index:03d} ") for index, m in enumerate(recent)
        ]
        _write_system(
            "funkrecent",
            recent_entries,
            {f"{m['id']}{TOKEN_EXT['funkrecent']}": str(m["id"]) for m in recent},
        )

        # Favourites
        favourites = [m for m in mods if m.get("favourite")]
        fav_entries = [_mod_entry(m) for m in favourites]
        _write_system(
            "funkfavourites",
            fav_entries,
            {f"{m['id']}{TOKEN_EXT['funkfavourites']}": str(m["id"]) for m in favourites},
        )

        # Collections (flat list with collection prefix)
        coll_entries: list[dict[str, Any]] = []
        coll_tokens: dict[str, str] = {}
        for collection in library.list_collections():
            cid = str(collection.get("id"))
            cname = str(collection.get("name") or cid)
            for index, mod_id in enumerate(collection.get("mods", [])):
                record = by_id.get(str(mod_id))
                if not record:
                    continue
                token = f"{cid}__{mod_id}{TOKEN_EXT['funkcollections']}"
                coll_entries.append(_mod_entry(record, prefix=f"[{cname}] "))
                coll_entries[-1]["path"] = f"./{token}"
                coll_entries[-1]["token"] = token
                coll_tokens[token] = str(mod_id)
        _write_system("funkcollections", coll_entries, coll_tokens)

        # Other Games: Batocera ports dir, plus our Desktop Mode port when installed.
        _sync_desktop_port()

        # System list + settings
        cfg_dir = config.es_config_dir()
        cfg_dir.mkdir(parents=True, exist_ok=True)
        _write_text(cfg_dir / "es_systems_custom.cfg", build_systems_xml())
        _update_es_settings()

        # Remember what we wrote so later ES-side favourite changes can be merged.
        state = util.load_json(config.path("settings", "es-sync.json"), {})
        if not isinstance(state, dict):
            state = {}
        state["favourites"] = {str(m["id"]): bool(m.get("favourite")) for m in mods}
        state["synced"] = util.now_iso()
        util.save_json(config.path("settings", "es-sync.json"), state)
        return {
            "mods": len(mods),
            "engines": len(engine_entries),
            "recent": len(recent),
            "favourites": len(favourites),
            "collection_entries": len(coll_entries),
        }
    finally:
        _sync_lock = False


# --------------------------------------------------------------------------
# Desktop Mode port entry (only when the KDE rootfs is installed)
# --------------------------------------------------------------------------

def _sync_desktop_port() -> None:
    from . import desktop

    ports_dir = config.roms_dir() / "ports"
    ports_dir.mkdir(parents=True, exist_ok=True)
    port_file = ports_dir / "Desktop Mode.sh"
    gamelist = ports_dir / "gamelist.xml"
    root: ET.Element
    if gamelist.is_file():
        try:
            root = ET.parse(gamelist).getroot()
            if root.tag != "gameList":
                raise ET.ParseError("not a gameList")
        except (ET.ParseError, OSError):
            root = ET.Element("gameList")
    else:
        root = ET.Element("gameList")
    existing = None
    for game in root.findall("game"):
        if (game.findtext("path") or "").strip() == "./Desktop Mode.sh":
            existing = game
            break
    if desktop.plasma_installed():
        launcher = desktop.desktop_dir() / "fs-desktop-launch.sh"
        if not launcher.is_file():
            launcher = config.app_dir() / "scripts" / "desktop" / "fs-desktop-launch.sh"
        script = (
            "#!/bin/bash\n"
            "# FunkStation Desktop Mode launcher (created by 'funkstation sync').\n"
            f'ROOT="${{FUNKSTATION_ROOT:-/userdata/funkstation}}"\n'
            f'exec /bin/bash "$ROOT/desktop/fs-desktop-launch.sh" 2>/dev/null || exec /bin/bash "{launcher}"\n'
        )
        _write_text(port_file, script)
        try:
            port_file.chmod(0o755)
        except OSError:
            pass
        if existing is None:
            existing = ET.SubElement(root, "game")
            ET.SubElement(existing, "path").text = "./Desktop Mode.sh"
            ET.SubElement(existing, "name").text = "Desktop Mode"
            ET.SubElement(existing, "desc").text = (
                "Switch to KDE Plasma Desktop Mode. Mods, engines, saves and settings "
                "are shared with Gaming Mode. Press the Desktop Mode exit button or F1 "
                "to return to Gaming Mode."
            )
            ET.SubElement(existing, "image").text = str(config.app_dir() / "assets" / "desktop-mode.png")
        _write_text(gamelist, '<?xml version="1.0"?>\n' + ET.tostring(root, encoding="unicode") + "\n")
    else:
        if port_file.exists():
            try:
                port_file.unlink()
            except OSError:
                pass
        if existing is not None:
            root.remove(existing)
            _write_text(gamelist, '<?xml version="1.0"?>\n' + ET.tostring(root, encoding="unicode") + "\n")


# --------------------------------------------------------------------------
# Theme rendering (data-only, rendered from FunkStation's own XML template)
# --------------------------------------------------------------------------

def _theme_asset(theme: dict[str, Any], key: str, filename: str) -> Path | None:
    assets = theme.get("assets") or {}
    if key and assets.get(key) and Path(assets[key]).is_file():
        return Path(assets[key])
    folder = Path(str(theme.get("folder") or ""))
    candidate = folder / "art" / filename
    if candidate.is_file():
        return candidate
    default = config.app_dir() / "assets" / "themes" / "default" / filename
    if default.is_file():
        return default
    return None


def _find_theme_art(theme: dict[str, Any], names: list[str]) -> Path | None:
    folder = Path(str(theme.get("folder") or ""))
    for name in names:
        candidate = folder / "art" / name
        if candidate.is_file():
            return candidate
    for name in names:
        candidate = config.app_dir() / "assets" / "themes" / "default" / name
        if candidate.is_file():
            return candidate
    return None


def _render_theme_xml(palette: dict[str, str], has_sounds: bool) -> str:
    p = {key: _es_colour(value) for key, value in palette.items()}
    bg = p["background"]
    panel = p.get("panel", p["background2"])
    text = p["text"]
    muted = p["muted"]
    primary = p["primary"]
    secondary = p["secondary"]
    sound_block = (
        '    <sound name="directory">\n      <path>./sounds</path>\n    </sound>\n' if has_sounds else ""
    )
    # Element rows for the metadata block (labels on the left, values on the right).
    meta_labels = ["players", "genre", "developer", "publisher", "releasedate"]
    meta_rows: list[str] = []
    for index, key in enumerate(meta_labels):
        y = 0.599 + index * 0.0248
        meta_rows.append(
            f'    <text name="md_lbl_{key}">\n      <pos>0.546 {y:.4f}</pos>\n    </text>'
        )
    for index, key in enumerate(["players", "genre", "developer", "publisher"]):
        y = 0.599 + index * 0.0248
        meta_rows.append(
            f'    <text name="md_{key}">\n      <pos>0.625 {y:.4f}</pos>\n    </text>'
        )
    meta_rows.append(
        f'    <datetime name="md_releasedate">\n      <pos>0.625 {0.599 + 4 * 0.0248:.4f}</pos>\n    </datetime>'
    )
    meta_xml = "\n".join(meta_rows)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!--
  FunkStation theme for EmulationStation (data-only, generated by FunkStation).
  Edit themes through theme.json files; this file is regenerated on theme apply.
  Layout inspired by Batocera's EmulationStation theme format (formatVersion 4).
-->
<theme>
  <formatVersion>4</formatVersion>

  <!-- System View (main carousel) -->
  <view name="system">
{sound_block}    <image name="background" extra="true">
      <path>./art/system-bg.png</path>
      <origin>0 0</origin>
      <pos>0 0</pos>
      <size>1 1</size>
      <tile>false</tile>
    </image>

    <image name="logo" extra="true">
      <path>./art/system-logo.png</path>
      <origin>0.5 0.5</origin>
      <pos>0.5 0.255</pos>
      <maxSize>0.62 0.22</maxSize>
    </image>

    <image name="bottom" extra="true">
      <color>{bg}e6</color>
      <origin>0 1</origin>
      <pos>0 1</pos>
      <size>1 0.095</size>
    </image>
    <image name="accent-bottom" extra="true">
      <color>{primary}ff</color>
      <origin>0 1</origin>
      <pos>0 1</pos>
      <size>1 0.006</size>
    </image>
    <image name="accent-top" extra="true">
      <color>{secondary}cc</color>
      <origin>0 0</origin>
      <pos>0 0</pos>
      <size>1 0.005</size>
    </image>

    <text name="tagline" extra="true">
      <text>FUNKSTATION ALPHA  -  PRESS START TO FUNK</text>
      <alignment>center</alignment>
      <fontPath>./fonts/DejaVuSans-Bold.ttf</fontPath>
      <fontSize>0.022</fontSize>
      <color>{secondary}</color>
      <pos>0.5 0.800</pos>
      <size>0.6 0.04</size>
      <origin>0.5 0.5</origin>
    </text>

    <text name="info1, info2, info3, info4, info5, info6, info7, info8, info9, info10" extra="true">
      <alignment>left</alignment>
      <fontPath>./fonts/DejaVuSans-Bold.ttf</fontPath>
      <fontSize>0.020</fontSize>
      <color>{text}</color>
      <size>0.55 0.030</size>
    </text>
    <text name="info1" extra="true"><pos>0.035 0.923</pos></text>
    <text name="info2" extra="true"><pos>0.035 0.948</pos></text>

    <helpsystem name="help">
      <fontPath>./fonts/DejaVuSans-Bold.ttf</fontPath>
      <fontSize>0.024</fontSize>
      <textColor>{text}</textColor>
      <iconColor>{primary}</iconColor>
    </helpsystem>
  </view>

  <!-- Game View (FNF Mods, Engines, Recently Played, Favourites, Collections, Other Games) -->
  <view name="basic, detailed">
    <image name="background" extra="true">
      <path>./art/game-bg.png</path>
      <origin>0 0</origin>
      <pos>0 0</pos>
      <size>1 1</size>
    </image>

    <image name="top" extra="true">
      <color>{bg}db</color>
      <origin>0 0</origin>
      <pos>0 0</pos>
      <size>1 0.128</size>
    </image>
    <image name="top-accent" extra="true">
      <color>{primary}ff</color>
      <origin>0 0</origin>
      <pos>0 0.128</pos>
      <size>1 0.004</size>
    </image>
    <image name="top-accent2" extra="true">
      <color>{secondary}cc</color>
      <origin>0 0</origin>
      <pos>0 0.132</pos>
      <size>1 0.002</size>
    </image>

    <image name="bottom" extra="true">
      <color>{bg}e6</color>
      <origin>0 1</origin>
      <pos>0 1</pos>
      <size>1 0.066</size>
    </image>
    <image name="bottom-accent" extra="true">
      <color>{secondary}cc</color>
      <origin>0 1</origin>
      <pos>0 1</pos>
      <size>1 0.004</size>
    </image>

    <helpsystem name="help">
      <fontPath>./fonts/DejaVuSans-Bold.ttf</fontPath>
      <fontSize>0.025</fontSize>
      <textColor>{text}</textColor>
      <iconColor>{primary}</iconColor>
    </helpsystem>

    <!-- System logo (top-left); each system theme overrides the path -->
    <image name="logo">
      <path>./art/system-logo.png</path>
      <origin>0 0.5</origin>
      <pos>0.035 0.066</pos>
      <maxSize>0.34 0.082</maxSize>
    </image>

    <!-- Game list -->
    <image name="gamelist-matte" extra="true">
      <color>{bg}c4</color>
      <origin>0.5 0.5</origin>
      <pos>0.215 0.535</pos>
      <size>0.375 0.745</size>
    </image>
    <image name="gamelist-accent" extra="true">
      <color>{primary}99</color>
      <origin>0 0.5</origin>
      <pos>0.0275 0.535</pos>
      <size>0.004 0.745</size>
    </image>

    <textlist name="gamelist">
      <fontPath>./fonts/DejaVuSans-Bold.ttf</fontPath>
      <pos>0.04 0.185</pos>
      <size>0.34 0.70</size>
      <fontSize>0.029</fontSize>
      <lineSpacing>1.42</lineSpacing>
      <horizontalMargin>0.018</horizontalMargin>
      <alignment>left</alignment>
      <forceUppercase>0</forceUppercase>
      <primaryColor>{text}</primaryColor>
      <secondaryColor>{muted}</secondaryColor>
      <selectorColor>{primary}cc</selectorColor>
      <selectedColor>ffffff</selectedColor>
    </textlist>

    <!-- Cover art -->
    <image name="cover-frame" extra="true">
      <color>{primary}80</color>
      <origin>0 0</origin>
      <pos>0.535 0.150</pos>
      <size>0.325 0.425</size>
    </image>
    <image name="cover-matte" extra="true">
      <color>{panel}f5</color>
      <origin>0 0</origin>
      <pos>0.540 0.158</pos>
      <size>0.315 0.409</size>
    </image>
    <image name="md_image">
      <origin>0.5 0.5</origin>
      <pos>0.6975 0.3625</pos>
      <maxSize>0.295 0.385</maxSize>
    </image>

    <!-- Metadata labels: Players / Genre / Developer / Publisher / Release date -->
    <text name="md_lbl_players, md_lbl_genre, md_lbl_developer, md_lbl_publisher, md_lbl_releasedate">
      <fontPath>./fonts/DejaVuSans-Bold.ttf</fontPath>
      <fontSize>0.0130</fontSize>
      <color>{secondary}</color>
      <size>0.075 0.020</size>
      <forceUppercase>1</forceUppercase>
    </text>
    <text name="md_players, md_genre, md_developer, md_publisher">
      <fontPath>./fonts/DejaVuSans-Bold.ttf</fontPath>
      <fontSize>0.0150</fontSize>
      <color>{text}</color>
      <size>0.230 0.022</size>
    </text>
    <datetime name="md_releasedate">
      <fontPath>./fonts/DejaVuSans-Bold.ttf</fontPath>
      <fontSize>0.0150</fontSize>
      <color>{text}</color>
    </datetime>
{meta_xml}

    <!-- Description panel -->
    <image name="desc-matte" extra="true">
      <color>{panel}f5</color>
      <origin>0 0</origin>
      <pos>0.535 0.590</pos>
      <size>0.325 0.335</size>
    </image>
    <image name="desc-accent" extra="true">
      <color>{secondary}cc</color>
      <origin>0 0</origin>
      <pos>0.535 0.590</pos>
      <size>0.325 0.004</size>
    </image>

    <text name="md_description">
      <fontPath>./fonts/DejaVuSans-Bold.ttf</fontPath>
      <fontSize>0.0138</fontSize>
      <lineSpacing>1.28</lineSpacing>
      <color>{text}</color>
      <pos>0.546 0.728</pos>
      <size>0.303 0.190</size>
      <alignment>left</alignment>
    </text>
  </view>
</theme>
"""


def render_es_theme(theme: dict[str, Any]) -> Path:
    """Render the EmulationStation theme folder for a validated theme."""
    target = config.es_themes_dir() / ES_THEME_ID
    target_resolved = target.resolve()
    themes_root = config.es_themes_dir().resolve()
    if themes_root not in target_resolved.parents:
        raise RuntimeError("refusing to render a theme outside the user theme directory")
    if target.exists():
        shutil.rmtree(target)
    art_dir = target / "art"
    fonts_dir = target / "fonts"
    art_dir.mkdir(parents=True, exist_ok=True)
    fonts_dir.mkdir(parents=True, exist_ok=True)

    folder = Path(str(theme.get("folder") or "."))
    assets = theme.get("assets") or {}

    # Font
    font_src = Path(assets["font"]) if assets.get("font") else config.app_dir() / "assets" / "fonts" / "DejaVuSans-Bold.ttf"
    shutil.copyfile(font_src, fonts_dir / "DejaVuSans-Bold.ttf")

    # Backgrounds and brand logo
    background = _theme_asset(theme, "background", "bg.png")
    if background is not None:
        shutil.copyfile(background, art_dir / "system-bg.png")
        shutil.copyfile(background, art_dir / "game-bg.png")
    brand_logo = _theme_asset(theme, "logo", "logo.png")
    if brand_logo is not None:
        shutil.copyfile(brand_logo, art_dir / "system-logo.png")

    # Per-system logos
    for system in CAROUSEL:
        source = None
        candidate = folder / "art" / f"logo-{system}.png"
        if candidate.is_file():
            source = candidate
        else:
            default = config.app_dir() / "assets" / "systems" / f"logo-{system}.png"
            if default.is_file():
                source = default
        if source is not None:
            shutil.copyfile(source, art_dir / f"logo-{system}.png")

    # Startup artwork (data only; copied for the boot splash)
    startup_art = assets.get("startup_art")
    has_sounds = False
    sound_files = theme.get("sound_files") or []
    if sound_files:
        sounds_dir = target / "sounds"
        sounds_dir.mkdir(parents=True, exist_ok=True)
        for sound in sound_files:
            src = Path(sound)
            if src.is_file():
                shutil.copyfile(src, sounds_dir / src.name)
                has_sounds = True

    palette = theme.get("palette") or {}
    _write_text(target / "theme.xml", _render_theme_xml(palette, has_sounds))

    per_system = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- FunkStation per-system theme (generated). Includes the root theme.xml. -->
<theme>
  <formatVersion>4</formatVersion>
  <include>./../theme.xml</include>
  <view name="system">
    <image name="logo" extra="true">
      <path>./../art/logo-{ES_THEME_ID_PLACEHOLDER}.png</path>
      <origin>0.5 0.5</origin>
      <pos>0.5 0.255</pos>
      <maxSize>0.66 0.22</maxSize>
    </image>
  </view>
  <view name="basic, detailed">
    <image name="logo">
      <path>./../art/logo-{ES_THEME_ID_PLACEHOLDER}.png</path>
      <origin>0 0.5</origin>
      <pos>0.035 0.066</pos>
      <maxSize>0.34 0.082</maxSize>
    </image>
  </view>
</theme>
"""
    for system in CAROUSEL:
        if (art_dir / f"logo-{system}.png").is_file():
            folder_path = target / system
            folder_path.mkdir(parents=True, exist_ok=True)
            _write_text(
                folder_path / "theme.xml",
                per_system.replace(ES_THEME_ID_PLACEHOLDER, system),
            )
    # Startup art for the splash dir is handled by the caller (apply_theme).
    return target


ES_THEME_ID_PLACEHOLDER = "__SYSTEM__"


def apply_theme(theme: dict[str, Any]) -> dict[str, Any]:
    """Render a validated theme and make it the active EmulationStation theme."""
    target = render_es_theme(theme)
    _update_es_settings()
    # Theme startup artwork replaces the boot logo when provided (data only).
    assets = theme.get("assets") or {}
    startup_art = assets.get("startup_art")
    if startup_art and Path(startup_art).is_file():
        splash_dir = config.splash_dir()
        try:
            splash_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(startup_art), splash_dir / "boot-logo.png")
        except OSError as exc:
            util.log_event("themes", f"could not copy startup art: {exc}")
    util.log_event("themes", f"rendered EmulationStation theme for {theme.get('id')} at {target}")
    return {"path": str(target)}


# --------------------------------------------------------------------------
# Sync all, frontend restart
# --------------------------------------------------------------------------

def sync_all() -> dict[str, Any]:
    config.ensure_layout()
    result = sync_library()
    active = themes.active_theme()
    try:
        apply_theme(themes.get_theme(active))
    except Exception as exc:
        util.log_event("frontend", f"theme {active} could not be applied: {exc}")
        try:
            apply_theme(themes.get_theme("funkstation-neon"))
        except Exception as exc2:
            util.log_event("frontend", f"default theme could not be applied: {exc2}")
    return result


def restart_frontend() -> bool:
    """Ask Batocera to restart EmulationStation. Returns True if a restart was requested."""
    if os.environ.get("FUNKSTATION_NO_RESTART"):
        return False
    swissknife = "/usr/bin/batocera-es-swissknife"
    if not Path(swissknife).exists():
        return False
    try:
        subprocess.Popen(
            [swissknife, "--restart"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        util.log_event("frontend", "EmulationStation restart requested")
        return True
    except OSError as exc:
        util.log_event("frontend", f"EmulationStation restart failed: {exc}")
        return False
