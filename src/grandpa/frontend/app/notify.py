"""Tell the user a reply is ready when the Grandpa window is not in front.

Two signals, both best effort and Windows only:

* a Windows notification (``winotify``, already used by reminders), and
* the taskbar button flashes until the window is opened (``FlashWindowEx``).

The page decides when to call this (only when it does not have focus), so
nothing pops up while the user is looking at the window.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

ICON = Path(__file__).with_name("grandpa.ico")
_FLASHW_TRAY = 0x00000002
_FLASHW_TIMERNOFG = 0x0000000C


class _FlashInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("hwnd", ctypes.c_void_p),
        ("dwFlags", ctypes.c_uint),
        ("uCount", ctypes.c_uint),
        ("dwTimeout", ctypes.c_uint),
    ]


def _clip(text: str, limit: int) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def window_handle(window: Any) -> int | None:
    """The native handle of a pywebview window (WinForms backend), or None."""
    try:
        from System import Func  # type: ignore[import-not-found]

        form = window.native
        return int(form.Invoke(Func[object](lambda: form.Handle.ToInt64())))
    except Exception:  # noqa: BLE001 - any backend without a form
        return None


def flash_taskbar(hwnd: int | None) -> bool:
    """Flash the taskbar button until the window comes to the front."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        info = _FlashInfo(
            ctypes.sizeof(_FlashInfo), hwnd, _FLASHW_TRAY | _FLASHW_TIMERNOFG, 0, 0
        )
        ctypes.windll.user32.FlashWindowEx(ctypes.byref(info))
        return True
    except Exception:  # noqa: BLE001
        logger.debug("taskbar flash failed", exc_info=True)
        return False


def show_toast(title: str, text: str) -> bool:
    """A Windows notification with Grandpa's icon."""
    if sys.platform != "win32":
        return False
    try:
        from winotify import Notification  # type: ignore[import-not-found]
    except ImportError:
        return False
    try:
        toast = Notification(
            app_id="Grandpa",
            title=_clip(title, 60) or "Grandpa",
            msg=_clip(text, 180),
            icon=str(ICON) if ICON.exists() else "",
        )
        toast.show()
        return True
    except Exception:  # noqa: BLE001
        logger.debug("notification failed", exc_info=True)
        return False


def reply_ready(window: Any, title: Any, text: Any) -> dict[str, bool]:
    """Notification + taskbar flash for a finished reply."""
    toast = show_toast(str(title or "Grandpa"), str(text or "Your reply is ready."))
    flashed = flash_taskbar(window_handle(window)) if window is not None else False
    return {"toast": toast, "flash": flashed}


__all__ = ["flash_taskbar", "reply_ready", "show_toast", "window_handle"]
