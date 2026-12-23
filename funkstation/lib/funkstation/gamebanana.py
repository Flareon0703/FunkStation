"""GameBanana integration (public apiv11 endpoints, read-only browsing + downloads).

Only official public endpoints are used, with a clear User-Agent, a minimum
delay between requests, no login, no cookies and no bypass of any access
control. If GameBanana blocks or rate-limits a request, FunkStation reports
it and the local library keeps working offline. Mods are downloaded only on
an explicit user command, straight from the original source, and are
imported through the same archive validation as local imports.
"""
from __future__ import annotations

import datetime as _dt
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable

from . import util

GAME_ID = 8694  # Friday Night Funkin' on GameBanana
API_BASE = "https://gamebanana.com/apiv11"
DEFAULT_UA = "FunkStation/0.1.0-alpha (Batocera-derived FNF gaming OS; public API client)"
MAX_DOWNLOAD_BYTES = 2 * 1024**3


class GameBananaError(RuntimeError):
    """Raised when a GameBanana request fails or returns unusable data."""


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in ("script", "style"):
            self._skip += 1
        elif tag in ("br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4"):
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        elif tag in ("p", "div", "li", "h1", "h2", "h3", "h4"):
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def html_to_text(value: str | None) -> str:
    """Convert GameBanana HTML descriptions to plain text without executing anything."""
    if not value:
        return ""
    parser = _TextExtractor()
    try:
        parser.feed(value)
        parser.close()
        text = "".join(parser.parts)
    except Exception:
        text = re.sub(r"<[^>]+>", " ", value)
    text = html.unescape(html.unescape(text))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _iso(timestamp: Any) -> str | None:
    try:
        return _dt.datetime.fromtimestamp(int(timestamp), _dt.timezone.utc).replace(microsecond=0).isoformat()
    except (TypeError, ValueError, OSError):
        return None


def _image_urls(media: Any) -> list[str]:
    urls: list[str] = []
    if not isinstance(media, dict):
        return urls
    for image in media.get("_aImages", []) or []:
        if not isinstance(image, dict):
            continue
        base = image.get("_sBaseUrl")
        name = image.get("_sFile")
        if isinstance(base, str) and isinstance(name, str) and base.startswith("https://") and name:
            candidate = f"{base.rstrip('/')}/{name}"
            if candidate.startswith("https://images.gamebanana.com/"):
                urls.append(candidate)
    return urls


def _avatar_url(submitter: Any) -> str | None:
    if isinstance(submitter, dict):
        avatar = submitter.get("_sAvatarUrl")
        if isinstance(avatar, str) and avatar.startswith("https://images.gamebanana.com/"):
            return avatar
    return None


class GameBananaClient:
    """Small public API client with injectable transport for tests."""

    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_UA,
        min_interval: float = 1.0,
        timeout: float = 20.0,
        transport: Callable[[str, dict[str, str], float], bytes] | None = None,
    ) -> None:
        self.user_agent = user_agent
        self.min_interval = min_interval
        self.timeout = timeout
        self._transport = transport or self._urllib_get
        self._last_request = 0.0

    # -- transport ---------------------------------------------------------
    def _headers(self) -> dict[str, str]:
        return {"User-Agent": self.user_agent, "Accept": "application/json, */*;q=0.5"}

    def _urllib_get(self, url: str, headers: dict[str, str], timeout: float) -> bytes:
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()

    def _get_json(self, url: str) -> Any:
        wait = self.min_interval - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()
        try:
            raw = self._transport(url, self._headers(), self.timeout)
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise GameBananaError("GameBanana rate limit reached (HTTP 429). Wait and try again.") from exc
            raise GameBananaError(f"GameBanana request failed: HTTP {exc.code}") from exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise GameBananaError(f"GameBanana is not reachable: {exc}") from exc
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise GameBananaError("GameBanana returned a response that is not JSON") from exc

    # -- mapping -----------------------------------------------------------
    @staticmethod
    def _summary(record: dict[str, Any]) -> dict[str, Any]:
        submitter = record.get("_aSubmitter") if isinstance(record.get("_aSubmitter"), dict) else {}
        screenshots = _image_urls(record.get("_aPreviewMedia"))
        return {
            "id": int(record.get("_idRow", 0)),
            "name": str(record.get("_sName", "Untitled")),
            "creator": str(submitter.get("_sName", "Unknown")),
            "version": str(record.get("_sVersion", "") or ""),
            "url": str(record.get("_sProfileUrl", "")),
            "has_files": bool(record.get("_bHasFiles", True)),
            "updated": _iso(record.get("_tsDateUpdated")),
            "screenshots": screenshots,
            "thumbnail": next((url for url in screenshots if url), None),
            "avatar": _avatar_url(submitter),
        }

    # -- public API --------------------------------------------------------
    def browse(self, page: int = 1, sort: str = "default") -> dict[str, Any]:
        """Browse FNF mods from the GameBanana subfeed (page starts at 1)."""
        page = max(1, int(page))
        query = urllib.parse.urlencode(
            {"_nPage": page, "_sSort": sort, "_csvModelInclusions": "Mod"}
        )
        data = self._get_json(f"{API_BASE}/Game/{GAME_ID}/Subfeed?{query}")
        if not isinstance(data, dict) or not isinstance(data.get("_aRecords"), list):
            raise GameBananaError("unexpected GameBanana response for browse")
        meta = data.get("_aMetadata") if isinstance(data.get("_aMetadata"), dict) else {}
        return {
            "page": page,
            "total": int(meta.get("_nRecordCount", 0) or 0),
            "per_page": int(meta.get("_nPerpage", 15) or 15),
            "mods": [self._summary(r) for r in data["_aRecords"] if isinstance(r, dict)],
        }

    def search(self, query: str, page: int = 1) -> dict[str, Any]:
        """Search FNF mods on GameBanana."""
        text = query.strip()
        if not text:
            raise GameBananaError("search query must not be empty")
        params = urllib.parse.urlencode(
            {"_sSearchString": text, "_idGame": GAME_ID, "_sModel": "Mod", "_nPage": max(1, int(page))}
        )
        data = self._get_json(f"{API_BASE}/Util/Search/Results?{params}")
        if not isinstance(data, dict) or not isinstance(data.get("_aRecords"), list):
            raise GameBananaError("unexpected GameBanana response for search")
        meta = data.get("_aMetadata") if isinstance(data.get("_aMetadata"), dict) else {}
        mods = [
            self._summary(r)
            for r in data["_aRecords"]
            if isinstance(r, dict) and r.get("_sModelName", "Mod") == "Mod"
        ]
        return {
            "query": text,
            "page": max(1, int(page)),
            "total": int(meta.get("_nRecordCount", 0) or 0),
            "mods": mods,
        }

    def mod_info(self, mod_id: int) -> dict[str, Any]:
        """Fetch full details for one mod, including screenshots, files and credits."""
        data = self._get_json(f"{API_BASE}/Mod/{int(mod_id)}/ProfilePage")
        if not isinstance(data, dict) or not data.get("_sName"):
            raise GameBananaError(f"mod not found: {mod_id}")
        if data.get("_bIsPrivate") or data.get("_bIsTrashed") or data.get("_bIsWithheld"):
            raise GameBananaError(f"mod {mod_id} is not publicly visible on GameBanana")
        summary = self._summary(data)
        files = []
        for item in data.get("_aFiles", []) or []:
            if not isinstance(item, dict):
                continue
            url = item.get("_sDownloadUrl")
            if not isinstance(url, str) or not url.startswith("https://"):
                continue
            files.append(
                {
                    "id": int(item.get("_idRow", 0) or 0),
                    "name": str(item.get("_sFile", "download.zip")),
                    "size": int(item.get("_nFilesize", 0) or 0),
                    "added": _iso(item.get("_tsDateAdded")),
                    "downloads": int(item.get("_nDownloadCount", 0) or 0),
                    "download_url": url,
                    "md5": str(item.get("_sMd5Checksum", "") or "").lower() or None,
                    "analysis": str(item.get("_sAnalysisResult", "") or ""),
                }
            )
        category = data.get("_aCategory") if isinstance(data.get("_aCategory"), dict) else {}
        submitter = data.get("_aSubmitter") if isinstance(data.get("_aSubmitter"), dict) else {}
        tags = []
        for tag in data.get("_aTags", []) or []:
            if isinstance(tag, dict) and tag.get("_sValue"):
                tags.append(f"{tag.get('_sTitle', 'Tag')}: {tag['_sValue']}")
        summary.update(
            {
                "description": html_to_text(data.get("_sText"))[:8000],
                "category": str(category.get("_sName", "") or ""),
                "licence": str(data.get("_sLicense", "") or ""),
                "added": _iso(data.get("_tsDateAdded")),
                "downloads": int(data.get("_nDownloadCount", 0) or 0),
                "likes": int(data.get("_nLikeCount", 0) or 0),
                "tags": tags,
                "files": files,
                "profile_url": str(submitter.get("_sProfileUrl", "") or ""),
            }
        )
        return summary

    def download_file(self, file_info: dict[str, Any], dest_dir: Path | str) -> Path:
        """Download one mod file from its official URL into dest_dir.

        Streams with a hard size limit, checks the MD5 from the API when one is
        published, and never overwrites another file.
        """
        url = str(file_info.get("download_url", ""))
        if not url.startswith("https://gamebanana.com/"):
            raise GameBananaError("refusing a download URL outside gamebanana.com")
        name = Path(str(file_info.get("name", "download.zip"))).name
        name = re.sub(r"[^A-Za-z0-9._ ()+\\-]", "_", name) or "download.zip"
        target_dir = Path(dest_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / name
        if target.exists():
            stem, suffix = target.stem, target.suffix
            target = target_dir / f"{stem}-{file_info.get('id', int(time.time()))}{suffix}"
        headers = {"User-Agent": self.user_agent, "Accept": "application/octet-stream, */*;q=0.5"}
        request = urllib.request.Request(url, headers=headers)
        wait = self.min_interval - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(request, timeout=max(self.timeout, 60.0)) as response, open(target, "wb") as output:
                total = 0
                while True:
                    block = response.read(1024 * 256)
                    if not block:
                        break
                    total += len(block)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise GameBananaError("download exceeds the 2 GiB size limit")
                    output.write(block)
        except urllib.error.HTTPError as exc:
            try:
                target.unlink()
            except OSError:
                pass
            if exc.code == 429:
                raise GameBananaError("GameBanana rate limit reached during download (HTTP 429)") from exc
            raise GameBananaError(
                f"download failed: HTTP {exc.code}. GameBanana may require a browser session for this file."
            ) from exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            try:
                target.unlink()
            except OSError:
                pass
            raise GameBananaError(f"download failed: {exc}") from exc
        finally:
            self._last_request = time.monotonic()
        expected = file_info.get("md5")
        if expected:
            actual = util.sha256_file(target)  # keep sha256 available for logging
            import hashlib
            digest = hashlib.md5()
            with open(target, "rb") as handle:
                for block in iter(lambda: handle.read(1024 * 256), b""):
                    digest.update(block)
            if digest.hexdigest().lower() != expected.lower():
                target.unlink()
                raise GameBananaError(f"MD5 mismatch for {name}; download rejected (sha256 {actual[:12]})")
        return target
