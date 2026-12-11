"""Is a newer Grandpa out? A free check against the website's version file.

The website (GitHub Pages) publishes ``version.json`` next to the install
page. The app reads it at most once a day and when the user presses Check in
Settings > Help. Nothing is downloaded or installed automatically: an update
is offered as a link, and the user runs the installer themselves.
"""

from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

VERSION_URL = "https://trhariharasudhan.github.io/Grandpa/version.json"
DOWNLOAD_PAGE = "https://trhariharasudhan.github.io/Grandpa/#download"
TIMEOUT = 8.0
DAY = 24 * 3600


def current_version() -> str:
    try:
        from grandpa import __version__

        return str(__version__)
    except Exception:  # noqa: BLE001
        return "0.0.0"


def _parts(version: str) -> tuple[int, ...]:
    """'1.2.10' -> (1, 2, 10); anything after the numbers is ignored."""
    numbers = re.match(r"\s*v?(\d+(?:\.\d+)*)", str(version or ""))
    if not numbers:
        return (0,)
    return tuple(int(n) for n in numbers.group(1).split("."))


def is_newer(latest: str, current: str) -> bool:
    a, b = _parts(latest), _parts(current)
    width = max(len(a), len(b))
    return a + (0,) * (width - len(a)) > b + (0,) * (width - len(b))


def _stamp() -> Path:
    return Path.home() / ".grandpa" / "update-check.json"


def _safe_link(url: Any) -> str:
    """Only our own site or GitHub is offered as a download link."""
    text = str(url or "")
    allowed = (
        "https://trhariharasudhan.github.io/",
        "https://github.com/trhariharasudhan/",
    )
    return text if text.startswith(allowed) else DOWNLOAD_PAGE


def check(force: bool = False, http: Any = None) -> dict[str, Any]:
    """``{current, latest, update, notes, url}``; ``skipped`` when checked today."""
    current = current_version()
    stamp = _stamp()
    if not force:
        try:
            last = json.loads(stamp.read_text(encoding="utf-8"))
            if time.time() - float(last.get("at", 0)) < DAY:
                return {**last.get("result", {}), "current": current, "skipped": True}
        except (OSError, ValueError, AttributeError):
            pass
    try:
        if http is None:
            import httpx

            http = httpx.Client(timeout=TIMEOUT, follow_redirects=True)
        with http as client:
            response = client.get(VERSION_URL, headers={"Cache-Control": "no-cache"})
            if response.status_code != 200:
                return {
                    "current": current,
                    "error": f"Update check failed ({response.status_code}).",
                }
            data = response.json()
    except Exception as exc:  # noqa: BLE001 - offline is ordinary
        log.info("update check skipped: %s", exc)
        return {"current": current, "error": "Couldn't reach the Grandpa website."}
    latest = str(data.get("version", "")) if isinstance(data, dict) else ""
    result = {
        "current": current,
        "latest": latest,
        "update": bool(latest) and is_newer(latest, current),
        "notes": str(data.get("notes", ""))[:300] if isinstance(data, dict) else "",
        "url": _safe_link(data.get("download") if isinstance(data, dict) else ""),
    }
    try:
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(
            json.dumps({"at": time.time(), "result": result}), encoding="utf-8"
        )
    except OSError:
        pass
    return result


__all__ = ["check", "current_version", "is_newer"]
