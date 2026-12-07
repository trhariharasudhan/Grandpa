"""Ctrl+Alt+A, always listening: turns Grandpa's orb on and off. Windows only.

A tiny process started at sign-in (``pythonw -m grandpa.frontend.ui.orb_hotkey``)
that owns one global key and does one thing with it:

* orb off -> start ``grandpa orb`` (the ring appears in a few seconds);
* orb on  -> ask it to close (it disappears at once).

Why not the Start-menu shortcut's own key: Windows sometimes stops running a
shortcut's key until the shortcut is saved again, and each press had to start
a fresh Python first. This listener is already running, so a press acts at
once and never gets lost. It loads nothing but ctypes until the key is used.
"""

from __future__ import annotations

import logging
import sys
import threading
import time

logger = logging.getLogger(__name__)

HOTKEY_ID = 0x6702
MODIFIERS = 0x0001 | 0x0002 | 0x4000  # MOD_ALT | MOD_CONTROL | MOD_NOREPEAT
KEY = 0x41  # A
LABEL = "Ctrl+Alt+A"
#: A second press within this many seconds is ignored (a double tap is not
#: "on, then off again").
DEBOUNCE = 1.5


def on_press() -> str:
    """Turn the orb off if it is on, else on. Returns "off" or "on"."""
    from grandpa.frontend.ui.orb_toggle import toggle

    return toggle()


def claim_listener() -> bool:
    """Only one listener at a time (the sign-in entry may run more than once)."""
    from grandpa.frontend.app.launch import claim

    return claim("orb-hotkey")


def run() -> int:  # pragma: no cover - needs a Windows desktop
    if sys.platform != "win32":
        print("The orb key works on Windows only.")
        return 1
    if not claim_listener():
        return 0
    import ctypes
    import ctypes.wintypes as wt

    user32 = ctypes.windll.user32
    if not user32.RegisterHotKey(None, HOTKEY_ID, MODIFIERS, KEY):
        logger.warning("%s is taken by another program", LABEL)
        return 2
    last = 0.0
    message = wt.MSG()
    try:
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == 0x0312 and message.wParam == HOTKEY_ID:  # WM_HOTKEY
                now = time.monotonic()
                if now - last < DEBOUNCE:
                    continue
                last = now
                # Off the message thread, so a slow start never blocks keys.
                threading.Thread(target=on_press, daemon=True).start()
    finally:
        user32.UnregisterHotKey(None, HOTKEY_ID)
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
