"""Command line interface for FunkStation.

Run: funkstation <group> <command> [options]
All library, engine, music and theme operations are available here and are
used by the EmulationStation launchers and the Desktop Mode tools.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import (
    config,
    desktop,
    engines,
    gamebanana,
    launcher,
    library,
    maintenance,
    music,
    themes,
    util,
)


def _print_json(value: Any) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def _mod_line(record: dict[str, Any]) -> str:
    star = "*" if record.get("favourite") else " "
    return (
        f"{star} {record['id']:<28} {record.get('name', '')[:32]:<32} "
        f"{(record.get('engine') or 'unknown'):<16} {record.get('compatibility', 'unknown'):<10} "
        f"{record.get('last_played') or 'never'}"
    )


def _print_mod(record: dict[str, Any], detailed: bool = False) -> None:
    print(f"Name: {record.get('name')} ({record['id']})")
    print(f"  Creator: {record.get('creator') or 'Unknown'}")
    print(f"  Version: {record.get('version') or '?'}   Active payload: {record.get('active_version')}")
    print(f"  Engine: {record.get('engine')} {record.get('engine_version', '')}   Format: {record.get('format')}")
    print(f"  Compatibility: {record.get('compatibility')} - {record.get('compatibility_detail')}")
    print(f"  Favourite: {'yes' if record.get('favourite') else 'no'}   Play count: {record.get('play_count', 0)}   Last played: {record.get('last_played') or 'never'}")
    if record.get("collections"):
        print(f"  Collections: {', '.join(record['collections'])}")
    if record.get("description"):
        print(f"  Description: {record['description']}")
    if detailed:
        print(f"  Source: {record.get('source')}")
        print(f"  Artwork: {record.get('artwork') or 'none'}")
        for version in record.get("versions", []):
            files = len(version.get("files", {}))
            print(f"  Version {version.get('id')} (label {version.get('label')}): {files} files, {util.human_size(int(version.get('bytes', 0)))} installed {version.get('installed')}")
        print(f"  Payload path: {config.path('mods', record['id'], 'versions', str(record.get('active_version')), 'payload')}")
        print(f"  Save path: {config.path('saves', record['id'], 'home')}")


# --------------------------------------------------------------------------
# Handlers
# --------------------------------------------------------------------------

def cmd_status(_args: argparse.Namespace) -> int:
    print(f"FunkStation {config.VERSION}")
    print(f"Data root: {config.data_root()}")
    mods = library.list_mods()
    print(f"Mods: {len(mods)} | Engines installed: {', '.join(r['engine_id'] for r in engines.installed_engines()) or 'none'}")
    print(f"Theme: {themes.active_theme()}")
    try:
        print("Music: " + music.format_status(music.status()).splitlines()[0])
    except Exception as exc:
        print(f"Music: unavailable ({exc})")
    print(f"Desktop Mode: {desktop.status_text()}")
    return 0


def cmd_first_run(_args: argparse.Namespace) -> int:
    config.ensure_layout()
    seeded = library.seed_builtin_mods()
    music.ensure_defaults()
    try:
        themes.apply_theme(themes.active_theme())
    except Exception as exc:
        print(f"theme apply failed: {exc}", file=sys.stderr)
    from . import frontend

    frontend.sync_all()
    print(f"FunkStation first-run complete. Seeded mods: {', '.join(seeded) or 'none (already seeded)'}")
    return 0


def cmd_sync(_args: argparse.Namespace) -> int:
    config.ensure_layout()
    library.seed_builtin_mods()
    music.ensure_defaults()
    from . import frontend

    frontend.sync_all()
    print("Library, engine and EmulationStation files synchronised.")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    text = maintenance.diagnostics_text()
    if args.save:
        target = Path(args.save)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"Diagnostics saved to {target}")
    print(text)
    return 0


def cmd_selfcheck(args: argparse.Namespace) -> int:
    report = maintenance.selfcheck()
    if args.json:
        _print_json(report)
    else:
        print(f"FunkStation self-check: {'OK' if report['ok'] else 'PROBLEMS FOUND'}")
        print(f"  App files checked: {report['checked']} (missing {len(report['missing'])}, modified {len(report['modified'])})")
        for rel in report["missing"][:20]:
            print(f"    missing: {rel}")
        for rel in report["modified"][:20]:
            print(f"    modified: {rel}")
        for mod in report["mods"]:
            print(f"  Mod {mod['id']}: {'OK' if mod.get('ok') else 'NEEDS ATTENTION'}")
        for warning in report["warnings"]:
            print(f"  warning: {warning}")
    return 0 if report["ok"] else 1


def cmd_recover(args: argparse.Namespace) -> int:
    report = maintenance.recover()
    if args.json:
        _print_json(report)
    else:
        for action in report["actions"]:
            print(f"done: {action}")
        for warning in report["warnings"]:
            print(f"warning: {warning}")
        print("Recovery complete." if report["ok"] else "Recovery complete with warnings.")
    return 0


def cmd_backup(args: argparse.Namespace) -> int:
    if args.backup_action == "create":
        result = maintenance.create_backup(full=args.full)
        print(f"Backup created: {result['path']} ({result['files']} files, {util.human_size(result['bytes'])})")
    elif args.backup_action == "list":
        rows = maintenance.list_backups()
        if not rows:
            print("No backups yet. Create one with: funkstation backup create")
        for row in rows:
            print(f"{row['name']}  {util.human_size(row['bytes'])}  {row['modified']}")
    elif args.backup_action == "restore":
        result = maintenance.restore_backup(args.name)
        print(f"Restored {result['restored_files']} configuration files from {result['backup']}.")
        print(f"A pre-restore backup was saved as {result['pre_restore_backup']}.")
    return 0


def cmd_frontend(args: argparse.Namespace) -> int:
    from . import frontend

    if args.frontend_action == "sync":
        frontend.sync_all()
        print("Frontend files regenerated.")
    elif args.frontend_action == "restart":
        ok = frontend.restart_frontend()
        print("Frontend restart requested." if ok else "Could not request a frontend restart on this system.")
        return 0 if ok else 1
    return 0


# -- mods -------------------------------------------------------------------

def cmd_mods(args: argparse.Namespace) -> int:
    action = args.mods_action
    if action == "list":
        mods = library.find_mods(engine=args.engine, favourite=True if args.favourites else None, collection=args.collection, search=args.search)
        if not mods:
            print("No mods match. Import one with: funkstation mods import <file.zip>")
        for record in mods:
            print(_mod_line(record))
        return 0
    if action == "info":
        _print_mod(library.get_mod(args.mod_id), detailed=True)
        return 0
    if action == "import":
        record = library.import_mod(
            args.path,
            update_of=args.update,
            mod_id=args.id,
            name=args.name,
            creator=args.creator,
            description=args.description,
            version=args.version,
            engine=args.engine,
        )
        print(f"Installed {record['name']} [{record['id']}] version {record['active_version']} (format {record['format']}, engine {record['engine']}).")
        if record.get("compatibility") == "untested":
            print("Compatibility: untested. Launch it once to record a launch result.")
        return 0
    if action == "edit":
        record = library.edit_mod(args.mod_id, name=args.name, description=args.description, creator=args.creator, cover=args.cover)
        print(f"Updated {record['id']}: {record['name']}")
        return 0
    if action == "favourite":
        record = library.set_favourite(args.mod_id, not args.off)
        print(f"{record['name']}: favourite = {'yes' if record['favourite'] else 'no'}")
        return 0
    if action == "uninstall":
        result = library.uninstall_mod(args.mod_id, purge_saves=args.purge_saves)
        print(f"Uninstalled {result['name']} [{result['id']}]. Saves: {'removed' if result['removed_saves'] else 'kept'}.")
        return 0
    if action == "verify":
        report = library.verify_mod(args.mod_id)
        print(f"{args.mod_id} ({report['version']}): {'OK - all files match' if report['ok'] else 'DIFFERENCES FOUND'} ({report['files']} recorded files)")
        for key in ("missing", "modified", "extra"):
            if report[key]:
                print(f"  {key}: {', '.join(report[key][:10])}{' ...' if len(report[key]) > 10 else ''}")
        return 0 if report["ok"] else 1
    if action == "repair":
        report = library.repair_mod(args.mod_id)
        print(f"{args.mod_id}: {report['message']} (repaired={report['repaired']}, ok={report['ok']})")
        return 0 if report["ok"] else 1
    if action == "launch":
        try:
            rc = launcher.launch_mod(args.mod_id, version_id=args.version, song=args.song)
        except launcher.LaunchError as exc:
            print(f"Launch failed: {exc}", file=sys.stderr)
            return 1
        print(f"Engine exited with code {rc}.")
        return rc
    return 2


def cmd_collections(args: argparse.Namespace) -> int:
    action = args.collections_action
    if action == "list":
        collections = library.list_collections()
        if not collections:
            print("No collections yet. Create one with: funkstation collections create <name>")
        for collection in collections:
            print(f"{collection['id']:<24} {collection['name']:<28} {len(collection.get('mods', []))} mods")
    elif action == "create":
        collection = library.create_collection(args.name)
        print(f"Created collection {collection['name']} [{collection['id']}]")
    elif action == "add":
        collection = library.add_to_collection(args.name, args.mod_id)
        print(f"Added {args.mod_id} to {collection['name']} ({len(collection['mods'])} mods)")
    elif action == "remove":
        collection = library.remove_from_collection(args.name, args.mod_id)
        print(f"Removed {args.mod_id} from {collection['name']} ({len(collection['mods'])} mods)")
    elif action == "delete":
        library.delete_collection(args.name)
        print(f"Deleted collection {args.name}")
    elif action == "show":
        collection = library.get_collection(args.name)
        if not collection:
            print(f"Collection not found: {args.name}", file=sys.stderr)
            return 1
        print(f"{collection['name']} [{collection['id']}]:")
        for mod_id in collection.get("mods", []):
            try:
                record = library.get_mod(mod_id)
                print(f"  {mod_id}: {record['name']} (installed)")
            except library.LibraryError:
                print(f"  {mod_id}: (not installed)")
    return 0


def cmd_versions(args: argparse.Namespace) -> int:
    record = library.get_mod(args.mod_id)
    if args.select:
        record = library.select_version(args.mod_id, args.select)
        print(f"Active version for {record['name']} is now {record['active_version']} (label {record['version']}).")
        return 0
    for version in record.get("versions", []):
        marker = "*" if version["id"] == record.get("active_version") else " "
        print(f"{marker} {version['id']:<6} label={version.get('label', ''):<12} files={len(version.get('files', {})):<5} installed={version.get('installed')}")
    return 0


# -- engines ----------------------------------------------------------------

def cmd_engines(args: argparse.Namespace) -> int:
    action = args.engines_action
    if action == "adapters":
        for row in engines.catalog():
            adapter = row["adapter"]
            state = "installed" if row["installed"] else "not installed"
            print(f"{adapter['engine_id']:<18} {adapter['display_name']:<22} {adapter['engine_version']:<10} {adapter.get('support_status', ''):<22} {state}")
        return 0
    if action == "list":
        rows = engines.installed_engines()
        if not rows:
            print("No engines installed.")
        for row in rows:
            adapter = row["adapter"]
            print(f"{adapter['engine_id']} {adapter['engine_version']} - {adapter['display_name']} ({'built-in' if row['install'].get('builtin') else 'user-installed'})")
        return 0
    if action == "info":
        adapter = engines.get_adapter(args.engine_id)
        print(engines.describe_engine(adapter, engines.install_info(args.engine_id)))
        print("Dependencies: " + ", ".join(adapter.get("dependencies", [])))
        print("Detection signatures: " + ", ".join(adapter.get("detection_signatures", [])))
        print("Provenance: " + json.dumps(adapter.get("provenance", {}), ensure_ascii=False))
        return 0
    if action == "install":
        info = engines.install_engine_archive(args.engine_id, args.archive, replace=args.replace)
        print(f"Installed {args.engine_id} {info.get('version')}.")
        return 0
    if action == "uninstall":
        engines.uninstall_engine(args.engine_id)
        print(f"Uninstalled {args.engine_id}.")
        return 0
    if action == "demo":
        try:
            rc = launcher.launch_mod(args.mod_id, song=args.song)
        except launcher.LaunchError as exc:
            print(f"Launch failed: {exc}", file=sys.stderr)
            return 1
        return rc
    return 2


# -- music ------------------------------------------------------------------

def _music_reply(command: dict[str, Any], *, need_daemon: bool = True) -> dict[str, Any]:
    if need_daemon and not music.daemon_running():
        music.start_daemon()
    return music.send_command(command)


def cmd_music(args: argparse.Namespace) -> int:
    action = args.music_action
    try:
        if action == "status":
            print(music.format_status(music.status()))
            return 0
        if action == "start":
            print(music.format_status(music.start_daemon()))
            return 0
        if action == "stop":
            if music.daemon_running():
                music.send_command({"cmd": "quit"})
                print("Music player stopped.")
            else:
                print("Music player is not running.")
            return 0
        simple = {
            "play": {"cmd": "play", "playlist": getattr(args, "playlist", None)},
            "pause": {"cmd": "pause"},
            "resume": {"cmd": "resume"},
            "toggle": {"cmd": "toggle"},
            "next": {"cmd": "next"},
            "prev": {"cmd": "prev"},
        }
        if action in simple:
            command = {k: v for k, v in simple[action].items() if v is not None}
            print(music.format_status(_music_reply(command)))
            return 0
        if action == "shuffle":
            value = None if args.value in (None, "toggle") else args.value in ("on", "true", "1")
            print(music.format_status(_music_reply({"cmd": "shuffle", "value": value})))
            return 0
        if action == "repeat":
            print(music.format_status(_music_reply({"cmd": "repeat", "value": args.value})))
            return 0
        if action == "volume":
            print(music.format_status(_music_reply({"cmd": "volume", "value": args.value})))
            return 0
        if action == "playlists":
            for row in music.list_playlists():
                print(f"{row['id']:<20} {row['name']:<38} {row['count']} tracks{'' if not row['builtin'] else '  (built-in)'}")
            return 0
        if action == "tracks":
            tracks = music.list_tracks()
            if not tracks:
                print("No tracks yet. Add one with: funkstation music import <file>")
            for track in tracks:
                print(f"{track['id']:<28} {track['artist'][:20]:<20} {track['title']}  [{track['file']}]")
            return 0
        if action == "import":
            track = music.import_track(args.path, title=args.title, artist=args.artist, playlist=args.playlist)
            print(f"Imported '{track['title']}' by {track['artist']} as {track['id']}.")
            return 0
        if action == "presets":
            for row in music.preset_status():
                print(f"{'OK        ' if row['available'] else 'not found '} {row['title']}  -> place an instrumental at {row['file']}")
            return 0
        if action == "playlist":
            sub = args.playlist_action
            if sub == "create":
                data = music.create_playlist(args.name)
                print(f"Created playlist {data['name']} [{data['id']}]")
            elif sub == "delete":
                music.delete_playlist(args.name)
                print(f"Deleted playlist {args.name}")
            elif sub == "add":
                data = music.add_to_playlist(args.name, args.track_id)
                print(f"{args.track_id} added to {data['name']}")
            elif sub == "remove":
                data = music.remove_from_playlist(args.name, args.track_id)
                print(f"{args.track_id} removed from {data['name']}")
            return 0
    except music.MusicError as exc:
        print(f"Music error: {exc}", file=sys.stderr)
        return 1
    return 2


# -- gamebanana -------------------------------------------------------------

def cmd_gamebanana(args: argparse.Namespace) -> int:
    client = gamebanana.GameBananaClient(min_interval=1.2)
    try:
        if args.gb_action == "browse":
            result = client.browse(page=args.page)
            if args.json:
                _print_json(result)
            else:
                print(f"GameBanana FNF mods, page {result['page']} ({result['total']} total)")
                for mod in result["mods"]:
                    print(f"{mod['id']:<8} {mod['name'][:48]:<48} by {mod['creator'][:20]:<20} v{mod['version']}")
            return 0
        if args.gb_action == "search":
            result = client.search(args.query, page=args.page)
            if args.json:
                _print_json(result)
            else:
                print(f"Search '{result['query']}': {result['total']} results")
                for mod in result["mods"]:
                    print(f"{mod['id']:<8} {mod['name'][:48]:<48} by {mod['creator'][:20]:<20} v{mod['version']}")
            return 0
        if args.gb_action == "info":
            info = client.mod_info(args.mod_id)
            if args.json:
                _print_json(info)
            else:
                print(f"{info['name']} (mod {info['id']}) by {info['creator']}  version {info['version']}")
                print(f"Category: {info.get('category')}  Downloads: {info.get('downloads')}  Updated: {info.get('updated')}")
                print(f"URL: {info.get('url')}")
                print(f"Licence: {info.get('licence') or 'not stated by the author'}")
                if info.get("description"):
                    print("Description:\n" + info["description"][:1500])
                print(f"Screenshots: {len(info.get('screenshots', []))}")
                for index, item in enumerate(info.get("files", []), start=1):
                    print(f"File {index}: {item['name']} ({util.human_size(item['size'])}) analysis={item.get('analysis') or 'unknown'}")
            return 0
        if args.gb_action == "download":
            info = client.mod_info(args.mod_id)
            files = info.get("files") or []
            if not files:
                print("This mod has no downloadable files listed on GameBanana.", file=sys.stderr)
                return 1
            index = args.file - 1
            if index < 0 or index >= len(files):
                print(f"--file must be between 1 and {len(files)}", file=sys.stderr)
                return 1
            chosen = files[index]
            print(f"Downloading {chosen['name']} ({util.human_size(chosen['size'])}) from {info['url']} ...")
            dest_dir = config.path("downloads", "gamebanana", str(args.mod_id))
            path = client.download_file(chosen, dest_dir)
            print(f"Downloaded to {path}")
            if args.no_import:
                return 0
            if path.suffix.lower() != ".zip":
                print(f"Downloaded file type '{path.suffix}' is not a ZIP archive; FunkStation cannot import it yet. The file is kept in downloads/.")
                return 0
            record = library.import_mod(
                path,
                update_of=args.update,
                name=None,
                creator=info.get("creator") or None,
                description=(info.get("description") or "")[:4000] or None,
                version=info.get("version") or None,
            )
            record["source"] = {
                "type": "gamebanana",
                "mod_id": info["id"],
                "url": info.get("url"),
                "file": chosen["name"],
                "md5": chosen.get("md5"),
                "archive": util.sha256_file(path),
            }
            library._save_record(record)
            library._sync()
            print(f"Imported {record['name']} [{record['id']}]. Compatibility: {record['compatibility']} - {record['compatibility_detail']}")
            return 0
    except (gamebanana.GameBananaError, library.LibraryError) as exc:
        print(f"GameBanana: {exc}", file=sys.stderr)
        return 1
    return 2


# -- themes -----------------------------------------------------------------

def cmd_themes(args: argparse.Namespace) -> int:
    try:
        if args.themes_action == "list":
            active = themes.active_theme()
            for row in themes.list_themes():
                marker = "*" if row["id"] == active else " "
                state = "" if row["valid"] else "  INVALID: " + "; ".join(row["problems"])
                print(f"{marker} {row['id']:<22} {row['name']:<28} v{row['version']:<8} {'built-in' if row['builtin'] else 'user'}{state}")
            return 0
        if args.themes_action == "info":
            theme = themes.get_theme(args.theme_id)
            print(f"{theme.get('name')} [{theme['id']}] v{theme.get('version', '')}")
            print(f"Description: {theme.get('description', '')}")
            print("Palette: " + ", ".join(f"{k}={v}" for k, v in theme["palette"].items()))
            print(f"Layout: {theme['layout']}  Transition: {theme['transition']}  Playlist: {theme.get('playlist', '')}")
            return 0
        if args.themes_action == "apply":
            result = themes.apply_theme(args.theme_id)
            print(f"Applied theme {result['name']} [{result['id']}]. Restart the frontend to see it if it is running.")
            return 0
        if args.themes_action == "validate":
            problems = themes.validate_theme(args.folder)
            if problems:
                for problem in problems:
                    print(f"problem: {problem}", file=sys.stderr)
                return 1
            print("Theme is valid.")
            return 0
        if args.themes_action == "import":
            result = themes.import_theme(args.folder, args.id)
            print(f"Imported theme {result['id']}.")
            print("Activate it with: funkstation themes apply " + result["id"])
            return 0
    except themes.ThemeError as exc:
        print(f"Theme error: {exc}", file=sys.stderr)
        return 1
    return 2


# -- desktop ----------------------------------------------------------------

def cmd_desktop(args: argparse.Namespace) -> int:
    action = args.desktop_action
    if action == "status":
        print(desktop.status_text())
        return 0
    try:
        if action == "install":
            rc = desktop.install()
        elif action == "launch":
            rc = desktop.launch()
        elif action == "exit":
            rc = desktop.exit_session()
        else:
            return 2
    except desktop.DesktopError as exc:
        print(f"Desktop Mode: {exc}", file=sys.stderr)
        return 1
    return rc


def cmd_version(_args: argparse.Namespace) -> int:
    print(f"FunkStation {config.VERSION}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="funkstation", description="FunkStation command line tools")
    sub = parser.add_subparsers(dest="group", required=True)

    p = sub.add_parser("version")
    p.set_defaults(func=cmd_version)
    p = sub.add_parser("status")
    p.set_defaults(func=cmd_status)
    p = sub.add_parser("first-run")
    p.set_defaults(func=cmd_first_run)
    p = sub.add_parser("sync")
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("doctor", help="print a diagnostics report")
    p.add_argument("--save", help="also write the report to this path")
    p.set_defaults(func=cmd_doctor)
    p = sub.add_parser("diag", help="alias for doctor")
    p.add_argument("--save", help="also write the report to this path")
    p.set_defaults(func=cmd_doctor)
    p = sub.add_parser("selfcheck", help="verify application and mod file integrity")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_selfcheck)
    p = sub.add_parser("recover", help="rebuild configuration state without deleting user data")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_recover)

    p = sub.add_parser("backup")
    bsub = p.add_subparsers(dest="backup_action", required=True)
    b = bsub.add_parser("create")
    b.add_argument("--full", action="store_true", help="include saves, artwork and music files")
    b = bsub.add_parser("list")
    b = bsub.add_parser("restore")
    b.add_argument("name")
    p.set_defaults(func=cmd_backup)

    p = sub.add_parser("frontend")
    fsub = p.add_subparsers(dest="frontend_action", required=True)
    fsub.add_parser("sync")
    fsub.add_parser("restart")
    p.set_defaults(func=cmd_frontend)

    # mods
    p = sub.add_parser("mods", help="mod library")
    msub = p.add_subparsers(dest="mods_action", required=True)
    m = msub.add_parser("list")
    m.add_argument("--engine")
    m.add_argument("--favourites", "--favorites", action="store_true")
    m.add_argument("--collection")
    m.add_argument("--search")
    m = msub.add_parser("info")
    m.add_argument("mod_id")
    m = msub.add_parser("import")
    m.add_argument("path")
    m.add_argument("--name")
    m.add_argument("--creator")
    m.add_argument("--description")
    m.add_argument("--version")
    m.add_argument("--engine")
    m.add_argument("--update", metavar="MOD_ID", help="add this archive as a new version of an existing mod")
    m.add_argument("--id", metavar="MOD_ID", help="force a mod id for a new mod")
    m = msub.add_parser("edit")
    m.add_argument("mod_id")
    m.add_argument("--name")
    m.add_argument("--description")
    m.add_argument("--creator")
    m.add_argument("--cover")
    m = msub.add_parser("favourite")
    m.add_argument("mod_id")
    m.add_argument("--off", action="store_true")
    m = msub.add_parser("uninstall")
    m.add_argument("mod_id")
    m.add_argument("--purge-saves", action="store_true")
    m = msub.add_parser("verify")
    m.add_argument("mod_id")
    m = msub.add_parser("repair")
    m.add_argument("mod_id")
    m = msub.add_parser("launch")
    m.add_argument("mod_id")
    m.add_argument("--version", dest="version")
    m.add_argument("--song")
    p.set_defaults(func=cmd_mods)

    # collections
    p = sub.add_parser("collections", help="mod collections")
    csub = p.add_subparsers(dest="collections_action", required=True)
    csub.add_parser("list")
    c = csub.add_parser("create")
    c.add_argument("name")
    c = csub.add_parser("add")
    c.add_argument("name")
    c.add_argument("mod_id")
    c = csub.add_parser("remove")
    c.add_argument("name")
    c.add_argument("mod_id")
    c = csub.add_parser("delete")
    c.add_argument("name")
    c = csub.add_parser("show")
    c.add_argument("name")
    p.set_defaults(func=cmd_collections)

    # versions
    p = sub.add_parser("versions", help="list or select mod payload versions")
    p.add_argument("mod_id")
    p.add_argument("--select", metavar="VERSION_ID")
    p.set_defaults(func=cmd_versions)

    # engines
    p = sub.add_parser("engines", help="engine manager")
    esub = p.add_subparsers(dest="engines_action", required=True)
    esub.add_parser("adapters")
    esub.add_parser("list")
    e = esub.add_parser("info")
    e.add_argument("engine_id")
    e = esub.add_parser("install")
    e.add_argument("engine_id")
    e.add_argument("archive")
    e.add_argument("--replace", action="store_true")
    e = esub.add_parser("uninstall")
    e.add_argument("engine_id")
    e = esub.add_parser("demo")
    e.add_argument("--mod-id", default="neon-pulse")
    e.add_argument("--song")
    p.set_defaults(func=cmd_engines)

    # music
    p = sub.add_parser("music", help="menu music player and library")
    musub = p.add_subparsers(dest="music_action", required=True)
    musub.add_parser("status")
    musub.add_parser("start")
    musub.add_parser("stop")
    m = musub.add_parser("play")
    m.add_argument("playlist", nargs="?")
    musub.add_parser("pause")
    musub.add_parser("resume")
    musub.add_parser("toggle")
    musub.add_parser("next")
    musub.add_parser("prev")
    m = musub.add_parser("shuffle")
    m.add_argument("value", nargs="?", choices=("on", "off", "toggle"), default="toggle")
    m = musub.add_parser("repeat")
    m.add_argument("value", choices=music.REPEAT_MODES)
    m = musub.add_parser("volume")
    m.add_argument("value", type=int)
    musub.add_parser("playlists")
    musub.add_parser("tracks")
    m = musub.add_parser("import")
    m.add_argument("path")
    m.add_argument("--title")
    m.add_argument("--artist")
    m.add_argument("--playlist")
    musub.add_parser("presets")
    m = musub.add_parser("playlist")
    psub = m.add_subparsers(dest="playlist_action", required=True)
    x = psub.add_parser("create")
    x.add_argument("name")
    x = psub.add_parser("delete")
    x.add_argument("name")
    x = psub.add_parser("add")
    x.add_argument("name")
    x.add_argument("track_id")
    x = psub.add_parser("remove")
    x.add_argument("name")
    x.add_argument("track_id")
    p.set_defaults(func=cmd_music)

    # gamebanana
    p = sub.add_parser("gamebanana", help="GameBanana browse, search and download")
    gsub = p.add_subparsers(dest="gb_action", required=True)
    g = gsub.add_parser("browse")
    g.add_argument("--page", type=int, default=1)
    g.add_argument("--json", action="store_true")
    g = gsub.add_parser("search")
    g.add_argument("query")
    g.add_argument("--page", type=int, default=1)
    g.add_argument("--json", action="store_true")
    g = gsub.add_parser("info")
    g.add_argument("mod_id", type=int)
    g.add_argument("--json", action="store_true")
    g = gsub.add_parser("download")
    g.add_argument("mod_id", type=int)
    g.add_argument("--file", type=int, default=1, help="file number from 'gamebanana info' (default 1)")
    g.add_argument("--no-import", action="store_true")
    g.add_argument("--update", metavar="MOD_ID")
    p.set_defaults(func=cmd_gamebanana)

    # themes
    p = sub.add_parser("themes", help="theme system")
    tsub = p.add_subparsers(dest="themes_action", required=True)
    tsub.add_parser("list")
    t = tsub.add_parser("info")
    t.add_argument("theme_id")
    t = tsub.add_parser("apply")
    t.add_argument("theme_id")
    t = tsub.add_parser("validate")
    t.add_argument("folder")
    t = tsub.add_parser("import")
    t.add_argument("folder")
    t.add_argument("--id")
    p.set_defaults(func=cmd_themes)

    # desktop
    p = sub.add_parser("desktop", help="KDE Plasma Desktop Mode")
    dsub = p.add_subparsers(dest="desktop_action", required=True)
    dsub.add_parser("status")
    dsub.add_parser("install")
    dsub.add_parser("launch")
    dsub.add_parser("exit")
    p.set_defaults(func=cmd_desktop)

    # EmulationStation helpers (called by launcher token files)
    p = sub.add_parser("es-play", help=argparse.SUPPRESS)
    p.add_argument("token")
    p = sub.add_parser("es-engine", help=argparse.SUPPRESS)
    p.add_argument("token")

    args = parser.parse_args(argv)
    if args.group == "es-play":
        return launcher.es_play(args.token)
    if args.group == "es-engine":
        return launcher.es_engine(args.token)
    try:
        return int(args.func(args) or 0)
    except library.LibraryError as exc:
        print(f"Library error: {exc}", file=sys.stderr)
        return 1
    except engines.EngineError as exc:
        print(f"Engine error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
