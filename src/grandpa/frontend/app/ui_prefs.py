"""Look settings shared by the app and the orb (``~/.grandpa/ui.json``).

Only small, known keys are kept: today the interface font. The app writes
them from Settings > Appearance; the orb reads them when it starts.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

FONTS = ("grandpa", "serif", "geometric")
DEFAULTS: dict[str, str] = {"font": "grandpa"}


def _path() -> Path:
    return Path.home() / ".grandpa" / "ui.json"


def load() -> dict[str, str]:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(DEFAULTS)
    out = dict(DEFAULTS)
    if isinstance(data, dict) and data.get("font") in FONTS:
        out["font"] = data["font"]
    return out


def save(prefs: Any) -> bool:
    if not isinstance(prefs, dict) or prefs.get("font") not in FONTS:
        return False
    data = {**load(), "font": prefs["font"]}
    try:
        path = _path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(tmp, path)
        return True
    except OSError as exc:
        log.warning("could not save ui prefs: %s", exc)
        return False


__all__ = ["FONTS", "load", "save"]
