"""FunkStation mod library.

A mod is stored in its own folder under mods/<mod-id>/ with one or more
payload versions under versions/<version-id>/payload. Every install is
committed from a staging directory on the same filesystem. Metadata is kept
in settings/library.json and mirrored in mods/<mod-id>/mod.json so the
index can be rebuilt. Saves live in saves/<mod-id>/ and survive uninstall
unless the caller explicitly purges them.
"""
from __future__ import annotations

import datetime as _dt
import os
import re
import shutil
import stat
from pathlib import Path
from typing import Any

from . import archive, config, util

MOD_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
MOD_LIMITS = {
    "max_files": 10000,
    "max_total": 2 * 1024**3,
    "max_file": 512 * 1024**2,
}
IMAGE_LIMIT = 20 * 1024**2
COVER_NAMES = ("cover.png", "cover.jpg", "cover.jpeg", "cover.webp")


class LibraryError(ValueError):
    """Raised for invalid library operations."""


# --------------------------------------------------------------------------
# Index helpers
# --------------------------------------------------------------------------

def _library_file() -> Path:
    return config.path("settings", "library.json")


def _load_library() -> dict[str, Any]:
    data = util.load_json(_library_file())
    if not isinstance(data, dict) or not isinstance(data.get("mods"), dict):
        rebuilt = _rebuild_from_records()
        if rebuilt["mods"]:
            _save_library(rebuilt)
        return rebuilt
    return data


def _save_library(library: dict[str, Any]) -> None:
    util.save_json(_library_file(), library)


def _rebuild_from_records() -> dict[str, Any]:
    mods: dict[str, Any] = {}
    mods_dir = config.path("mods")
    if mods_dir.is_dir():
        for child in sorted(mods_dir.iterdir()):
            record_file = child / "mod.json"
            record = util.load_json(record_file)
            if isinstance(record, dict) and MOD_ID_RE.match(str(record.get("id", ""))):
                mods[record["id"]] = record
    return {"format": 1, "mods": mods}


def rebuild_index() -> dict[str, Any]:
    """Rebuild settings/library.json from the per-mod mod.json records."""
    library = _rebuild_from_records()
    _save_library(library)
    return library


def _check_mod_id(mod_id: str) -> str:
    if not isinstance(mod_id, str) or not MOD_ID_RE.match(mod_id):
        raise LibraryError(f"invalid mod id: {mod_id!r}")
    return mod_id


def _mod_dir(mod_id: str) -> Path:
    _check_mod_id(mod_id)
    return config.path("mods", mod_id)


def _payload_dir(mod_id: str, version_id: str) -> Path:
    if not re.match(r"^[a-z0-9][a-z0-9._-]{0,31}$", version_id):
        raise LibraryError(f"invalid version id: {version_id!r}")
    return _mod_dir(mod_id) / "versions" / version_id / "payload"


def _save_record(record: dict[str, Any]) -> None:
    record["updated"] = util.now_iso()
    mods_dir = _mod_dir(record["id"])
    mods_dir.mkdir(parents=True, exist_ok=True)
    util.save_json(mods_dir / "mod.json", record)
    library = _load_library()
    library["mods"][record["id"]] = record
    _save_library(library)


def _sync() -> None:
    try:
        from . import frontend
        frontend.sync_library()
    except Exception as exc:  # never fail a library operation on frontend sync
        util.log_event("library", f"frontend sync failed: {exc}")


def _new_record(mod_id: str, name: str) -> dict[str, Any]:
    stamp = util.now_iso()
    return {
        "id": mod_id,
        "name": name,
        "description": "",
        "creator": "",
        "version": "",
        "engine": "unknown",
        "engine_version": "",
        "format": "unknown",
        "compatibility": "unknown",
        "compatibility_detail": "Engine could not be identified; not launched",
        "favourite": False,
        "collections": [],
        "last_played": None,
        "play_count": 0,
        "created": stamp,
        "updated": stamp,
        "source": {},
        "active_version": None,
        "versions": [],
        "artwork": {},
        "tags": [],
    }


# --------------------------------------------------------------------------
# Detection and hashing
# --------------------------------------------------------------------------

def _read_pack(payload_root: Path) -> dict[str, Any] | None:
    pack_file = payload_root / "pack.json"
    try:
        if not pack_file.is_file() or pack_file.is_symlink() or pack_file.stat().st_size > 262144:
            return None
        data = util.load_json(pack_file)
        return data if isinstance(data, dict) else None
    except OSError:
        return None


def detect_payload(payload_root: Path, files: list[str]) -> dict[str, Any]:
    """Detect the mod format and engine from the payload layout.

    Detection is a hint, not proof of compatibility. Unknown layouts stay
    'unknown' and the UI must show that state.
    """
    pack = _read_pack(payload_root)
    result: dict[str, Any] = {
        "format": "unknown",
        "engine": None,
        "engine_version": None,
        "pack": pack or {},
        "confidence": "none",
    }
    if pack:
        fmt = str(pack.get("format", "")).strip().lower()
        if fmt == "funkpack":
            result.update(
                format="funkpack",
                engine="funkengine",
                engine_version=str(pack.get("engine_version") or "0.1.0"),
                confidence="manifest",
            )
            return result
        if "data/config/modpack.ini" in files:
            result.update(format="codename-engine", engine="codename-engine", confidence="likely")
        elif any(name.startswith("data/") for name in files):
            result.update(format="psych-engine", engine="psych-engine", confidence="likely")
        return result
    if "data/config/modpack.ini" in files:
        result.update(format="codename-engine", engine="codename-engine", confidence="likely")
    elif any(name.startswith("data/") for name in files):
        result.update(format="psych-engine", engine="psych-engine", confidence="likely")
    return result


def _hash_tree(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for rel in archive.list_files(root):
        hashes[rel] = util.sha256_file(root / rel)
    return hashes


def _safe_cover_source(payload_root: Path, pack: dict[str, Any]) -> Path | None:
    cover = pack.get("cover")
    if not isinstance(cover, str) or not cover:
        return None
    candidate = (payload_root / cover).resolve()
    try:
        candidate.relative_to(payload_root.resolve())
    except ValueError:
        return None
    if candidate.is_file() and not candidate.is_symlink():
        return candidate
    return None


def _valid_image(path: Path) -> str | None:
    """Return the canonical extension for a supported image, else None."""
    try:
        if path.stat().st_size > IMAGE_LIMIT:
            return None
        with open(path, "rb") as handle:
            head = handle.read(16)
    except OSError:
        return None
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    return None


def _install_cover(mod_id: str, source: Path) -> dict[str, str]:
    ext = _valid_image(source)
    if not ext:
        raise LibraryError("cover must be a PNG, JPEG or WebP image under 20 MB")
    art_dir = config.path("artwork", mod_id)
    art_dir.mkdir(parents=True, exist_ok=True)
    for old in COVER_NAMES:
        target = art_dir / old
        if target.exists():
            target.unlink()
    target = art_dir / f"cover{ext}"
    shutil.copyfile(source, target)
    os.chmod(target, 0o644)
    return {"cover": f"artwork/{mod_id}/cover{ext}"}


def _find_bundled_cover(payload_root: Path) -> Path | None:
    for name in ("cover.png", "cover.jpg", "cover.jpeg", "cover.webp", "art/cover.png", "art/cover.jpg"):
        candidate = payload_root / name
        if candidate.is_file() and not candidate.is_symlink() and _valid_image(candidate):
            return candidate
    return None


# --------------------------------------------------------------------------
# Install pipeline
# --------------------------------------------------------------------------

def _next_version_id(record: dict[str, Any]) -> str:
    numbers = []
    for version in record.get("versions", []):
        match = re.match(r"^v(\d+)$", str(version.get("id", "")))
        if match:
            numbers.append(int(match.group(1)))
    return f"v{max(numbers, default=0) + 1}"


def _commit_payload(
    payload_root: Path,
    *,
    mod_id: str | None,
    update_of: str | None,
    name: str | None,
    creator: str | None,
    description: str | None,
    version: str | None,
    engine: str | None,
    source: dict[str, Any],
    sync: bool,
    keep_source: Path | None = None,
) -> dict[str, Any]:
    files = archive.list_files(payload_root)
    if not files:
        raise LibraryError("the mod payload is empty")
    detected = detect_payload(payload_root, files)
    pack = detected["pack"]
    library = _load_library()

    if update_of:
        _check_mod_id(update_of)
        if update_of not in library["mods"]:
            raise LibraryError(f"mod not found: {update_of}")
        mod_id = update_of
        record = library["mods"][mod_id]
    else:
        raw_name = (name or pack.get("name") or pack.get("title") or "Imported Mod").strip()
        display_name = raw_name[:120] or "Imported Mod"
        if mod_id:
            _check_mod_id(mod_id)
            if mod_id in library["mods"]:
                raise LibraryError(f"mod id already exists: {mod_id}")
        else:
            base_slug = util.slugify(display_name, "mod")
            token_hash = util.sha256_bytes(
                (source.get("archive") or source.get("path") or util.new_id()).encode()
                        + display_name.encode()
            )[:6]
            mod_id = f"{base_slug}-{token_hash}"
            counter = 2
            while mod_id in library["mods"]:
                mod_id = f"{base_slug}-{token_hash}-{counter}"
                counter += 1
        record = _new_record(mod_id, display_name)

    resolved_engine = engine or detected["engine"] or record.get("engine") or "unknown"
    if detected["engine"] and not engine and record.get("versions"):
        # Keep the engine recorded for the previous version unless detection is clear.
        if detected["confidence"] == "manifest":
            resolved_engine = detected["engine"]
        else:
            resolved_engine = record.get("engine") or detected["engine"]
    engine_version = detected["engine_version"] or (
        record.get("engine_version") if update_of and detected["engine"] == record.get("engine") else ""
    )
    if resolved_engine != record.get("engine") and record.get("versions"):
        # Engine changed on an update: compatibility must be re-established.
        record["compatibility"] = "untested" if resolved_engine != "unknown" else "unknown"
        record["compatibility_detail"] = "Engine changed; not launched yet"
    elif not record.get("versions"):
        record["compatibility"] = "untested" if resolved_engine != "unknown" else "unknown"
        record["compatibility_detail"] = (
            "Not launched yet" if resolved_engine != "unknown" else "Engine could not be identified; not launched"
        )

    version_id = _next_version_id(record)
    payload_dest = _payload_dir(mod_id, version_id)
    payload_dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(payload_root), str(payload_dest))
    files = archive.list_files(payload_dest)
    hashes = _hash_tree(payload_dest)
    total_bytes = sum((payload_dest / rel).stat().st_size for rel in files)
    label = (version or str(pack.get("version") or "")).strip() or f"v{len(record['versions']) + 1}"

    record["versions"].append(
        {
            "id": version_id,
            "label": label[:40],
            "installed": util.now_iso(),
            "files": hashes,
            "bytes": total_bytes,
            "format": detected["format"],
        }
    )
    record["active_version"] = version_id
    record["format"] = detected["format"]
    record["engine"] = resolved_engine
    if engine_version:
        record["engine_version"] = str(engine_version)[:40]
    if name:
        record["name"] = name.strip()[:120] or record["name"]
    elif pack.get("name") or pack.get("title"):
        record["name"] = str(pack.get("name") or pack.get("title")).strip()[:120]
    if creator is not None:
        record["creator"] = creator.strip()[:120]
    elif pack.get("creator") or pack.get("artist"):
        record["creator"] = str(pack.get("creator") or pack.get("artist")).strip()[:120]
    if description is not None:
        record["description"] = description.strip()[:4000]
    elif pack.get("description"):
        record["description"] = str(pack.get("description")).strip()[:4000]
    if version:
        record["version"] = version.strip()[:40]
    elif pack.get("version"):
        record["version"] = str(pack.get("version")).strip()[:40]
    elif not record.get("version"):
        record["version"] = label[:40]

    # Artwork
    cover_source = _safe_cover_source(payload_dest, pack) or _find_bundled_cover(payload_dest)
    if cover_source:
        try:
            record["artwork"] = _install_cover(mod_id, cover_source)
        except LibraryError as exc:
            util.log_event("library", f"cover ignored for {mod_id}: {exc}")

    if keep_source and source.get("type") == "zip" and source.get("archive"):
        sources_dir = config.path("downloads", "sources")
        sources_dir.mkdir(parents=True, exist_ok=True)
        cached = sources_dir / f"{source['archive']}.zip"
        if not cached.exists():
            try:
                shutil.copyfile(keep_source, cached)
                os.chmod(cached, 0o644)
            except OSError as exc:
                util.log_event("library", f"could not cache source archive: {exc}")
    record["source"] = source
    _save_record(record)
    if sync:
        _sync()
    return record


def install_from_archive(
    archive_path: Path | str,
    *,
    update_of: str | None = None,
    mod_id: str | None = None,
    name: str | None = None,
    creator: str | None = None,
    description: str | None = None,
    version: str | None = None,
    engine: str | None = None,
    source_type: str = "zip",
    source_detail: str | None = None,
    limits: dict[str, int] | None = None,
    sync: bool = True,
) -> dict[str, Any]:
    """Validate and install a mod from a ZIP archive or 7z file (ZIP only)."""
    source_path = Path(archive_path)
    if not source_path.is_file():
        raise LibraryError(f"archive not found: {source_path}")
    if source_path.suffix.lower() != ".zip":
        raise LibraryError(
            f"unsupported archive format {source_path.suffix or '(none)'}; ZIP archives are supported"
        )
    archive_sha = util.sha256_file(source_path)
    staging = config.path("downloads", "staging", util.new_id("imp-"))
    staging.mkdir(parents=True, exist_ok=True)
    try:
        extracted = staging / "payload"
        archive.safe_extract_zip(source_path, extracted, limits or MOD_LIMITS)
        payload_root = archive.strip_single_root(extracted)
        source = {
            "type": source_type,
            "archive": archive_sha,
            "file": source_detail or source_path.name,
            "bytes": source_path.stat().st_size,
        }
        return _commit_payload(
            payload_root,
            mod_id=mod_id,
            update_of=update_of,
            name=name,
            creator=creator,
            description=description,
            version=version,
            engine=engine,
            source=source,
            sync=sync,
            keep_source=source_path,
        )
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def install_from_folder(
    folder: Path | str,
    *,
    update_of: str | None = None,
    mod_id: str | None = None,
    name: str | None = None,
    creator: str | None = None,
    description: str | None = None,
    version: str | None = None,
    engine: str | None = None,
    source_type: str = "folder",
    source_path_hint: str | None = None,
    sync: bool = True,
) -> dict[str, Any]:
    """Copy and install a mod from an unpacked folder."""
    source_folder = Path(folder)
    if not source_folder.is_dir():
        raise LibraryError(f"folder not found: {source_folder}")
    staging = config.path("downloads", "staging", util.new_id("imp-"))
    staging.mkdir(parents=True, exist_ok=True)
    try:
        extracted = staging / "payload"
        archive.copy_tree_safe(source_folder, extracted, MOD_LIMITS)
        payload_root = archive.strip_single_root(extracted)
        source = {
            "type": source_type,
            "path": source_path_hint or str(source_folder),
        }
        return _commit_payload(
            payload_root,
            mod_id=mod_id,
            update_of=update_of,
            name=name,
            creator=creator,
            description=description,
            version=version,
            engine=engine,
            source=source,
            sync=sync,
        )
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def import_mod(path: Path | str, **kwargs: Any) -> dict[str, Any]:
    """Import a mod from a ZIP archive or a folder."""
    source = Path(path)
    if source.is_dir():
        return install_from_folder(source, **kwargs)
    if source.is_file():
        return install_from_archive(source, **kwargs)
    raise LibraryError(f"import source not found: {source}")


# --------------------------------------------------------------------------
# Query and edit
# --------------------------------------------------------------------------

def get_mod(mod_id: str) -> dict[str, Any]:
    _check_mod_id(mod_id)
    library = _load_library()
    record = library["mods"].get(mod_id)
    if not record:
        raise LibraryError(f"mod not found: {mod_id}")
    return record


def list_mods() -> list[dict[str, Any]]:
    library = _load_library()
    return sorted(library["mods"].values(), key=lambda item: str(item.get("name", "")).lower())


def find_mods(
    *,
    engine: str | None = None,
    favourite: bool | None = None,
    collection: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    mods = list_mods()
    if engine:
        mods = [mod for mod in mods if mod.get("engine") == engine]
    if favourite is not None:
        mods = [mod for mod in mods if bool(mod.get("favourite")) == favourite]
    if collection:
        collection_id = util.slugify(collection)
        mods = [mod for mod in mods if collection_id in mod.get("collections", [])]
    if search:
        needle = search.lower()
        mods = [
            mod
            for mod in mods
            if needle in str(mod.get("name", "")).lower()
            or needle in str(mod.get("description", "")).lower()
            or needle in str(mod.get("creator", "")).lower()
        ]
    return mods


def edit_mod(
    mod_id: str,
    *,
    name: str | None = None,
    description: str | None = None,
    creator: str | None = None,
    cover: Path | str | None = None,
) -> dict[str, Any]:
    """Edit display metadata and optionally replace the cover artwork."""
    record = get_mod(mod_id)
    if name is not None:
        cleaned = name.strip()
        if not cleaned:
            raise LibraryError("the display name must not be empty")
        record["name"] = cleaned[:120]
    if description is not None:
        record["description"] = description.strip()[:4000]
    if creator is not None:
        record["creator"] = creator.strip()[:120]
    if cover is not None:
        cover_path = Path(cover)
        if not cover_path.is_file():
            raise LibraryError(f"cover image not found: {cover_path}")
        record["artwork"] = _install_cover(mod_id, cover_path)
    _save_record(record)
    _sync()
    return record


def set_favourite(mod_id: str, value: bool = True) -> dict[str, Any]:
    record = get_mod(mod_id)
    record["favourite"] = bool(value)
    _save_record(record)
    _sync()
    return record


def select_version(mod_id: str, version_id: str) -> dict[str, Any]:
    record = get_mod(mod_id)
    ids = [str(v.get("id")) for v in record.get("versions", [])]
    if version_id not in ids:
        raise LibraryError(f"version not found for {mod_id}: {version_id}")
    record["active_version"] = version_id
    version = next(v for v in record["versions"] if v["id"] == version_id)
    record["version"] = str(version.get("label") or version_id)
    record["format"] = str(version.get("format") or record.get("format", "unknown"))
    _save_record(record)
    _sync()
    return record


def uninstall_mod(mod_id: str, *, purge_saves: bool = False, sync: bool = True) -> dict[str, Any]:
    """Remove a mod's payload and metadata. Saves are kept unless purge_saves."""
    record = get_mod(mod_id)
    removed_saves = False
    mods_root = config.path("mods").resolve()
    mod_path = _mod_dir(mod_id).resolve()
    try:
        mod_path.relative_to(mods_root)
    except ValueError as exc:
        raise LibraryError("refusing to remove a path outside the mod store") from exc
    if mod_path.exists():
        shutil.rmtree(mod_path)
    art_path = config.path("artwork", mod_id).resolve()
    try:
        art_path.relative_to(config.path("artwork").resolve())
    except ValueError:
        art_path = None
    if art_path and art_path.exists():
        shutil.rmtree(art_path)
    if purge_saves:
        saves_path = config.path("saves", mod_id).resolve()
        try:
            saves_path.relative_to(config.path("saves").resolve())
        except ValueError:
            saves_path = None
        if saves_path and saves_path.exists():
            shutil.rmtree(saves_path)
            removed_saves = True
    library = _load_library()
    library["mods"].pop(mod_id, None)
    _save_library(library)
    # Remove the mod from all collections and drop empty collections' references.
    for collection in list_collections():
        if mod_id in collection.get("mods", []):
            collection["mods"] = [m for m in collection["mods"] if m != mod_id]
            util.save_json(config.path("collections", f"{collection['id']}.json"), collection)
    if sync:
        _sync()
    return {"id": mod_id, "name": record.get("name", mod_id), "removed_saves": removed_saves}


# --------------------------------------------------------------------------
# Collections
# --------------------------------------------------------------------------

def _collection_file(collection_id: str) -> Path:
    if not MOD_ID_RE.match(collection_id):
        raise LibraryError(f"invalid collection id: {collection_id!r}")
    return config.path("collections", f"{collection_id}.json")


def list_collections() -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    folder = config.path("collections")
    if folder.is_dir():
        for child in sorted(folder.glob("*.json")):
            data = util.load_json(child)
            if isinstance(data, dict) and data.get("id") and isinstance(data.get("mods"), list):
                result.append(data)
    return sorted(result, key=lambda item: str(item.get("name", "")).lower())


def get_collection(name_or_id: str) -> dict[str, Any] | None:
    key = util.slugify(name_or_id)
    data = util.load_json(_collection_file(key))
    if isinstance(data, dict):
        return data
    for collection in list_collections():
        if str(collection.get("name", "")).lower() == name_or_id.lower():
            return collection
    return None


def create_collection(name: str) -> dict[str, Any]:
    display = name.strip()
    if not display:
        raise LibraryError("the collection name must not be empty")
    collection_id = util.slugify(display, "collection")
    existing = get_collection(collection_id)
    if existing:
        raise LibraryError(f"collection already exists: {existing.get('name')}")
    data = {"id": collection_id, "name": display[:60], "mods": [], "created": util.now_iso()}
    util.save_json(_collection_file(collection_id), data)
    return data


def add_to_collection(name: str, mod_id: str) -> dict[str, Any]:
    record = get_mod(mod_id)
    collection = get_collection(name) or create_collection(name)
    if mod_id not in collection["mods"]:
        collection["mods"].append(mod_id)
        util.save_json(_collection_file(collection["id"]), collection)
    if collection["id"] not in record.get("collections", []):
        record.setdefault("collections", []).append(collection["id"])
        _save_record(record)
    _sync()
    return collection


def remove_from_collection(name: str, mod_id: str) -> dict[str, Any]:
    collection = get_collection(name)
    if not collection:
        raise LibraryError(f"collection not found: {name}")
    collection["mods"] = [m for m in collection["mods"] if m != mod_id]
    util.save_json(_collection_file(collection["id"]), collection)
    try:
        record = get_mod(mod_id)
        record["collections"] = [c for c in record.get("collections", []) if c != collection["id"]]
        _save_record(record)
    except LibraryError:
        pass
    _sync()
    return collection


def delete_collection(name: str) -> None:
    collection = get_collection(name)
    if not collection:
        raise LibraryError(f"collection not found: {name}")
    util.save_json if False else None
    path = _collection_file(collection["id"])
    if path.exists():
        path.unlink()
    library = _load_library()
    changed = False
    for record in library["mods"].values():
        if collection["id"] in record.get("collections", []):
            record["collections"] = [c for c in record["collections"] if c != collection["id"]]
            changed = True
    if changed:
        _save_library(library)
        for record in library["mods"].values():
            util.save_json(_mod_dir(record["id"]) / "mod.json", record)
    _sync()


# --------------------------------------------------------------------------
# Repair and verification
# --------------------------------------------------------------------------

def _repair_source(record: dict[str, Any]) -> tuple[str, Path] | None:
    source = record.get("source") or {}
    kind = source.get("type")
    if kind == "zip" and source.get("archive"):
        cached = config.path("downloads", "sources", f"{source['archive']}.zip")
        if cached.is_file():
            return ("zip", cached)
    if kind == "builtin" and source.get("path"):
        path = (config.app_dir() / source["path"]).resolve()
        if path.is_dir():
            return ("folder", path)
    if kind == "folder" and source.get("path"):
        path = Path(source["path"])
        if path.is_dir():
            return ("folder", path)
    return None


def verify_mod(mod_id: str) -> dict[str, Any]:
    """Compare the active payload with the recorded file hashes."""
    record = get_mod(mod_id)
    version_id = record.get("active_version")
    version = next((v for v in record.get("versions", []) if v.get("id") == version_id), None)
    if not version:
        raise LibraryError(f"mod has no active version: {mod_id}")
    payload = _payload_dir(mod_id, str(version_id))
    recorded: dict[str, str] = version.get("files", {})
    present = archive.list_files(payload) if payload.is_dir() else []
    missing = sorted(rel for rel in recorded if rel not in present)
    extra = sorted(rel for rel in present if rel not in recorded)
    modified = sorted(
        rel for rel in recorded if rel in present and util.sha256_file(payload / rel) != recorded[rel]
    )
    ok = not (missing or extra or modified)
    return {
        "mod_id": mod_id,
        "version": version_id,
        "ok": ok,
        "missing": missing,
        "modified": modified,
        "extra": extra,
        "files": len(recorded),
    }


def repair_mod(mod_id: str) -> dict[str, Any]:
    """Verify a mod and restore its active payload from the recorded source."""
    record = get_mod(mod_id)
    report = verify_mod(mod_id)
    payload = _payload_dir(mod_id, str(record["active_version"]))
    if payload.is_dir():
        for current, dirs, names in os.walk(payload):
            os.chmod(current, 0o755)
            for name in names:
                try:
                    os.chmod(os.path.join(current, name), 0o644)
                except OSError:
                    pass
    if report["ok"]:
        report.update({"repaired": False, "message": "All files match the recorded hashes."})
        return report
    source = _repair_source(record)
    if not source:
        report.update(
            {
                "repaired": False,
                "message": "Files differ from the record and no repair source is cached. Re-import the mod to restore it.",
            }
        )
        return report
    kind, path = source
    staging = config.path("downloads", "staging", util.new_id("rep-"))
    staging.mkdir(parents=True, exist_ok=True)
    old_payload = payload.parent / "payload.old"
    try:
        fresh = staging / "payload"
        if kind == "zip":
            archive.safe_extract_zip(path, fresh, MOD_LIMITS)
        else:
            archive.copy_tree_safe(path, fresh, MOD_LIMITS)
        fresh = archive.strip_single_root(fresh)
        for rel in archive.list_files(fresh):
            os.chmod(fresh / rel, 0o644)
        if not archive.list_files(fresh):
            report.update({"repaired": False, "message": "The repair source is empty."})
            return report
        if old_payload.exists():
            shutil.rmtree(old_payload)
        os.replace(payload, old_payload)
        os.replace(fresh, payload)
        shutil.rmtree(old_payload, ignore_errors=True)
        version = next(
            v for v in record["versions"] if v.get("id") == record.get("active_version")
        )
        version["files"] = _hash_tree(payload)
        _save_record(record)
        _sync()
        after = verify_mod(mod_id)
        report.update(
            {
                "ok": after["ok"],
                "repaired": True,
                "missing": after["missing"],
                "modified": after["modified"],
                "extra": after["extra"],
                "message": "Payload restored from the cached source and verified."
                if after["ok"]
                else "Payload restored, but verification still reports differences.",
            }
        )
        return report
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def record_launch(mod_id: str, exit_code: int) -> dict[str, Any]:
    """Record a launch result for compatibility and Recently Played."""
    record = get_mod(mod_id)
    record["last_played"] = util.now_iso()
    record["play_count"] = int(record.get("play_count", 0)) + 1
    if exit_code == 0:
        record["compatibility"] = "launched"
        record["compatibility_detail"] = (
            f"Launched OK on {record.get('engine', 'unknown')} "
            f"{record.get('engine_version', '')}".strip()
            + f" on {_dt.date.today().isoformat()} (launch exit 0; full gameplay not verified)"
        )
    else:
        record["compatibility"] = "failed"
        record["compatibility_detail"] = f"Last launch failed with exit code {exit_code}"
    _save_record(record)
    _sync()
    return record


# --------------------------------------------------------------------------
# Built-in content and maintenance
# --------------------------------------------------------------------------

def seed_builtin_mods() -> list[str]:
    """Install the bundled original demo mods once (never re-seeds after uninstall)."""
    seeded_file = config.path("settings", "seeded.json")
    state = util.load_json(seeded_file, {"mods": []})
    seeded = set(state.get("mods", []) if isinstance(state, dict) else [])
    installed: list[str] = []
    builtin_dir = config.app_dir() / "builtin-mods"
    if not builtin_dir.is_dir():
        return installed
    library = _load_library()
    for folder in sorted(builtin_dir.iterdir()):
        if not folder.is_dir():
            continue
        pack = _read_pack(folder)
        if not pack or str(pack.get("format", "")).lower() != "funkpack":
            continue
        mod_id = util.slugify(str(pack.get("id") or folder.name))
        if mod_id in seeded or mod_id in library["mods"]:
            seeded.add(mod_id)
            continue
        try:
            install_from_folder(
                folder,
                mod_id=mod_id,
                name=str(pack.get("name") or mod_id),
                source_type="builtin",
                source_path_hint=f"builtin-mods/{folder.name}",
                sync=False,
            )
            seeded.add(mod_id)
            installed.append(mod_id)
        except Exception as exc:
            util.log_event("library", f"could not seed built-in mod {folder.name}: {exc}")
    util.save_json(seeded_file, {"mods": sorted(seeded)})
    if installed:
        _sync()
    return installed
