"""Grandpa's own title bar: the window has no Windows frame, the page draws it.

The page's top bar becomes the title bar. Dragging it, double-clicking it,
the window buttons and the resize edges call into here; the moves themselves
are Windows' own (the same messages a normal title bar sends), so snapping to
the screen edges, Win+arrow keys and shaking still work.

Windows only; every function is a quiet no-op elsewhere or when something
fails, so a missing title bar can never break the app.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from typing import Any

logger = logging.getLogger(__name__)

WM_NCLBUTTONDOWN = 0x00A1
HTCAPTION = 2
EDGES = {
    "left": 10,
    "right": 11,
    "top": 12,
    "top-left": 13,
    "top-right": 14,
    "bottom": 15,
    "bottom-left": 16,
    "bottom-right": 17,
}
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWCP_ROUND = 2


def _form(window: Any) -> Any:
    return getattr(window, "native", None)


def _on_ui(window: Any, work: Any) -> Any:
    """Run ``work(hwnd)`` on the window's own thread; None if that fails."""
    form = _form(window)
    if form is None or sys.platform != "win32":
        return None
    try:
        from System import Func  # type: ignore[import-not-found]

        return form.Invoke(Func[object](lambda: work(int(form.Handle.ToInt64()))))
    except Exception:  # noqa: BLE001
        logger.debug("title bar call failed", exc_info=True)
        return None


def _start(window: Any, hit: int) -> bool:
    def work(hwnd: int) -> bool:
        user32 = ctypes.windll.user32
        user32.ReleaseCapture()
        user32.PostMessageW(ctypes.c_void_p(hwnd), WM_NCLBUTTONDOWN, hit, 0)
        return True

    return bool(_on_ui(window, work))


def begin_drag(window: Any) -> bool:
    """The user pressed on the bar: let Windows move the window."""
    return _start(window, HTCAPTION)


def begin_resize(window: Any, edge: Any) -> bool:
    hit = EDGES.get(str(edge))
    return _start(window, hit) if hit else False


def is_maximized(window: Any) -> bool:
    return bool(_on_ui(window, lambda hwnd: bool(ctypes.windll.user32.IsZoomed(hwnd))))


def toggle_maximize(window: Any) -> bool:
    """Maximise, or restore if already maximised. Returns the new state."""
    try:
        if is_maximized(window):
            window.restore()
            return False
        window.maximize()
        return True
    except Exception:  # noqa: BLE001
        logger.debug("maximise failed", exc_info=True)
        return False


def minimize(window: Any) -> None:
    try:
        window.minimize()
    except Exception:  # noqa: BLE001
        logger.debug("minimise failed", exc_info=True)


def close(window: Any) -> None:
    try:
        window.destroy()
    except Exception:  # noqa: BLE001
        logger.debug("close failed", exc_info=True)


def round_corners(window: Any) -> None:
    """Windows 11 rounds a frameless window's corners only when asked."""

    def work(hwnd: int) -> bool:
        value = ctypes.c_int(DWMWCP_ROUND)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd),
            DWMWA_WINDOW_CORNER_PREFERENCE,
            ctypes.byref(value),
            ctypes.sizeof(value),
        )
        return True

    _on_ui(window, work)


__all__ = [
    "EDGES",
    "begin_drag",
    "begin_resize",
    "close",
    "is_maximized",
    "minimize",
    "round_corners",
    "toggle_maximize",
]
