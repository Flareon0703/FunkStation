"""Safe handling of untrusted mod and engine archives.

Imported content is treated as untrusted: nothing is extracted outside the
destination directory, links and special files are rejected, executable bits
are stripped, encrypted archives are refused and size/count limits apply.
No file from an archive is ever executed or sourced.
"""
from __future__ import annotations

import os
import re
import shutil
import stat
import zipfile
from pathlib import Path
from typing import Any

DEFAULT_LIMITS: dict[str, int] = {
    "max_files": 20000,
    "max_total": 4 * 1024**3,   # 4 GiB uncompressed in total
    "max_file": 2 * 1024**3,    # 2 GiB for a single file
    "max_ratio": 500,           # uncompressed / compressed size per entry
    "max_path": 240,            # characters in a member path
}

_ALLOWED_COMPRESSION = {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED, zipfile.ZIP_BZIP2}
_DRIVE_RE = re.compile(r"^[A-Za-z]:")


class ArchiveError(ValueError):
    """Raised when an archive or folder fails a safety check."""


def _limits(overrides: dict[str, int] | None) -> dict[str, int]:
    merged = dict(DEFAULT_LIMITS)
    if overrides:
        merged.update(overrides)
    return merged


def normalize_member_name(name: str, max_path: int = 240) -> str:
    """Validate a ZIP member name and return its normalised relative path.

    Directories are returned without a trailing slash. An empty string is
    returned for a bare root directory entry.
    """
    if not isinstance(name, str) or not name:
        raise ArchiveError("archive contains an entry with an empty name")
    if "\x00" in name:
        raise ArchiveError(f"archive entry name contains a NUL byte: {name!r}")
    if "\\" in name:
        raise ArchiveError(f"archive entry uses a backslash path separator: {name!r}")
    if name.startswith("/") or _DRIVE_RE.match(name):
        raise ArchiveError(f"archive entry has an absolute path: {name!r}")
    if any(ord(ch) < 32 for ch in name):
        raise ArchiveError(f"archive entry name contains control characters: {name!r}")
    if len(name) > max_path:
        raise ArchiveError(f"archive entry path is too long ({len(name)} characters)")
    parts: list[str] = []
    for part in name.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise ArchiveError(f"archive entry escapes the destination: {name!r}")
        parts.append(part)
    return "/".join(parts)


def _unsafe_mode(info: zipfile.ZipInfo) -> str | None:
    mode = (info.external_attr >> 16) & 0xFFFF
    kind = stat.S_IFMT(mode)
    if kind == 0 or kind == stat.S_IFREG or kind == stat.S_IFDIR:
        return None
    if kind == stat.S_IFLNK:
        return "symbolic link"
    return "special file"


def inspect_zip(zip_path: Path | str, limits: dict[str, int] | None = None) -> list[dict[str, Any]]:
    """Inspect a ZIP archive without extracting it.

    Raises ArchiveError on any safety violation. Returns one dict per entry
    with keys: name (normalised), size, compress_size, is_dir.
    """
    lim = _limits(limits)
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    total = 0
    try:
        archive = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise ArchiveError(f"not a readable ZIP archive: {exc}") from exc
    with archive:
        if len(archive.infolist()) > lim["max_files"] * 2:
            # Cheap early guard before doing per-entry work.
            if len(archive.infolist()) > lim["max_files"]:
                raise ArchiveError(
                    f"archive has too many entries ({len(archive.infolist())} > {lim['max_files']})"
                )
        for info in archive.infolist():
            if info.flag_bits & 0x1:
                raise ArchiveError(f"encrypted archive entry is not supported: {info.filename!r}")
            if info.compress_type not in _ALLOWED_COMPRESSION:
                raise ArchiveError(
                    f"unsupported compression method {info.compress_type} for {info.filename!r}"
                )
            bad_kind = _unsafe_mode(info)
            if bad_kind:
                raise ArchiveError(f"archive entry is a {bad_kind}: {info.filename!r}")
            normalised = normalize_member_name(info.filename, lim["max_path"])
            is_dir = info.is_dir() or info.filename.endswith("/")
            if not normalised:
                if is_dir:
                    continue
                raise ArchiveError("archive contains a file with an empty name")
            if not is_dir and stat.S_ISDIR((info.external_attr >> 16) & 0xFFFF):
                is_dir = True
            key = normalised.lower()
            if key in seen:
                raise ArchiveError(f"archive contains duplicate entry: {normalised!r}")
            seen.add(key)
            if is_dir:
                entries.append({"name": normalised, "size": 0, "compress_size": 0, "is_dir": True})
                continue
            size = int(info.file_size)
            compressed = int(info.compress_size)
            if size < 0:
                raise ArchiveError(f"archive entry has an invalid size: {info.filename!r}")
            if size > lim["max_file"]:
                raise ArchiveError(
                    f"archive entry is too large ({size} bytes): {info.filename!r}"
                )
            if compressed > 0 and size > compressed * lim["max_ratio"] and size > 1024 * 1024:
                raise ArchiveError(
                    f"archive entry has a suspicious compression ratio: {info.filename!r}"
                )
            if compressed == 0 and size > 1024 * 1024:
                raise ArchiveError(
                    f"archive entry has a suspicious compression ratio: {info.filename!r}"
                )
            total += size
            if total > lim["max_total"]:
                raise ArchiveError(
                    f"archive expands to more than the limit of {lim['max_total']} bytes"
                )
            if len([e for e in entries if not e["is_dir"]]) + 1 > lim["max_files"]:
                raise ArchiveError(f"archive has too many files (limit {lim['max_files']})")
            entries.append(
                {"name": normalised, "size": size, "compress_size": compressed, "is_dir": False}
            )
    return entries


def _safe_target(dest: Path, rel: str) -> Path:
    target = (dest / rel).resolve()
    try:
        target.relative_to(dest.resolve())
    except ValueError as exc:
        raise ArchiveError(f"entry would escape the destination: {rel!r}") from exc
    return target


def safe_extract_zip(
    zip_path: Path | str, dest: Path | str, limits: dict[str, int] | None = None
) -> dict[str, Any]:
    """Validate and extract a ZIP archive into a new or empty directory.

    Every file is written with mode 0644. Returns {"files": [...], "bytes": n}.
    """
    lim = _limits(limits)
    entries = inspect_zip(zip_path, lim)
    dest_path = Path(dest)
    dest_path.mkdir(parents=True, exist_ok=True)
    files: list[str] = []
    total = 0
    with zipfile.ZipFile(zip_path) as archive:
        by_name = {normalize_member_name(i.filename, lim["max_path"]): i for i in archive.infolist()}
        for entry in entries:
            if entry["is_dir"]:
                _safe_target(dest_path, entry["name"]).mkdir(parents=True, exist_ok=True)
                continue
            target = _safe_target(dest_path, entry["name"])
            if target.exists():
                raise ArchiveError(f"destination file already exists: {entry['name']!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            info = by_name[entry["name"]]
            written = 0
            with archive.open(info) as source, open(target, "xb") as output:
                while True:
                    block = source.read(1024 * 256)
                    if not block:
                        break
                    written += len(block)
                    if written > entry["size"] or total + written > lim["max_total"]:
                        raise ArchiveError(f"archive entry is larger than declared: {entry['name']!r}")
                    output.write(block)
                output.flush()
                os.fsync(output.fileno())
            os.chmod(target, 0o644)
            total += written
            files.append(entry["name"])
    files.sort()
    return {"files": files, "bytes": total}


def copy_tree_safe(
    source: Path | str, dest: Path | str, limits: dict[str, int] | None = None
) -> dict[str, Any]:
    """Copy a folder tree with the same safety rules as a ZIP import.

    Symlinks and special files are rejected. Files are copied with mode 0644.
    """
    lim = _limits(limits)
    src = Path(source)
    dst = Path(dest)
    if not src.is_dir():
        raise ArchiveError(f"not a directory: {src}")
    if src.is_symlink():
        raise ArchiveError("the source folder must not be a symbolic link")
    dst.mkdir(parents=True, exist_ok=True)
    files: list[str] = []
    total = 0
    count = 0
    src_resolved = src.resolve()
    for current, dirs, names in os.walk(src, followlinks=False):
        current_path = Path(current)
        rel_dir = current_path.relative_to(src_resolved).as_posix()
        for name in list(dirs):
            full = current_path / name
            if full.is_symlink():
                raise ArchiveError(f"symbolic links are not allowed: {(full.relative_to(src_resolved)).as_posix()}")
        for name in names:
            full = current_path / name
            rel = name if rel_dir == "." else f"{rel_dir}/{name}"
            info = os.lstat(full)
            if stat.S_ISLNK(info.st_mode):
                raise ArchiveError(f"symbolic links are not allowed: {rel}")
            if not stat.S_ISREG(info.st_mode):
                raise ArchiveError(f"special files are not allowed: {rel}")
            if len(rel) > lim["max_path"]:
                raise ArchiveError(f"path is too long: {rel}")
            if info.st_size > lim["max_file"]:
                raise ArchiveError(f"file is too large ({info.st_size} bytes): {rel}")
            count += 1
            total += info.st_size
            if count > lim["max_files"]:
                raise ArchiveError(f"folder has too many files (limit {lim['max_files']})")
            if total > lim["max_total"]:
                raise ArchiveError(f"folder is larger than the limit of {lim['max_total']} bytes")
            target = dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(full, target, follow_symlinks=False)
            os.chmod(target, 0o644)
            files.append(rel)
    files.sort()
    return {"files": files, "bytes": total}


KEEP_ROOT_NAMES = ("data", "assets")


def strip_single_root(directory: Path | str) -> Path:
    """If directory holds exactly one folder and nothing else, return that folder.

    Top-level folders that are part of the mod format itself (data/, assets/)
    are never stripped, so a Psych Engine mod that contains only data/ keeps
    its layout for engine detection.
    """
    base = Path(directory)
    children = list(base.iterdir())
    if (
        len(children) == 1
        and children[0].is_dir()
        and not children[0].is_symlink()
        and children[0].name.lower() not in KEEP_ROOT_NAMES
    ):
        return children[0]
    return base


def list_files(root: Path | str) -> list[str]:
    """Sorted relative POSIX paths of all regular files under root."""
    base = Path(root)
    result: list[str] = []
    for current, _dirs, names in os.walk(base, followlinks=False):
        current_path = Path(current)
        for name in names:
            full = current_path / name
            if full.is_file() and not full.is_symlink():
                result.append(full.relative_to(base).as_posix())
    result.sort()
    return result
