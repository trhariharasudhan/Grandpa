"""A copy of the desktop app's chats in Grandpa's own folder.

The app keeps its chats in the WebView's storage, which Windows or a WebView
reset can wipe. After every change the page sends its whole chat list here
and it is written to ``<grandpa home>/chats/app-chats.json`` (atomically, the
previous copy kept as ``app-chats.prev.json``). When the page starts with no
chats but a copy exists, it asks for the copy and restores it.

Nothing is deleted here: the WebView storage stays the working copy, this is
the safety net. Incognito chats are never sent (the page does not save them).
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

MAX_BYTES = 25 * 1024 * 1024


def backup_dir() -> Path:
    from grandpa.core.runtime_paths import grandpa_home

    return grandpa_home() / "chats"


def _file() -> Path:
    return backup_dir() / "app-chats.json"


def save(text: Any) -> bool:
    """Store the page's chat list (JSON text). False when it is not valid."""
    if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_BYTES:
        return False
    try:
        data = json.loads(text)
    except ValueError:
        return False
    if not isinstance(data, dict) or not isinstance(data.get("chats"), list):
        return False
    target = _file()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        draft = target.with_suffix(".tmp")
        draft.write_text(text, encoding="utf-8")
        if target.exists():
            os.replace(target, target.with_name("app-chats.prev.json"))
        os.replace(draft, target)
        return True
    except OSError:
        logger.warning("could not back up the app's chats", exc_info=True)
        return False


def load() -> str:
    """The stored chat list as JSON text, or "" when there is none."""
    for name in ("app-chats.json", "app-chats.prev.json"):
        path = backup_dir() / name
        try:
            text = path.read_text(encoding="utf-8")
            data = json.loads(text)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("chats"), list):
            return text
    return ""


__all__ = ["backup_dir", "load", "save"]
