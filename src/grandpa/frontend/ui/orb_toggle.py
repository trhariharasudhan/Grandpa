"""Ctrl+Alt+A: turn the orb off if it is on, on if it is off. Kept tiny.

The Start-menu shortcut runs ``pythonw -m grandpa.frontend.ui.orb_toggle``.
Loading the whole command line first took about 4.5 s on Captain's laptop;
this module loads only what it needs (about 1 s), so "off" feels immediate.
Turning the orb on runs the normal ``grandpa orb`` right in this process
(started from the key) or as a new one (``toggle()`` from other code).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def _windowless_python() -> str:
    executable = Path(sys.executable)
    windowed = executable.with_name("pythonw.exe")
    if executable.name.lower() == "python.exe" and windowed.exists():
        return str(windowed)
    return str(executable)


def _end(pid: int | None) -> bool:
    """End the orb process ``pid``; False when there was none."""
    if pid is None:
        return False
    try:
        import psutil

        psutil.Process(pid).terminate()
    except Exception:  # noqa: BLE001 - already gone
        pass
    return True


def _wait_until_gone(window_state, running_pid, timeout: float = 10.0) -> None:
    """Wait (up to ``timeout`` s) for a closing orb's window and process to end."""
    import time

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if window_state() == "none" and running_pid("avatar") is None:
            return
        time.sleep(0.1)


def toggle(*, run_here: bool = False) -> str:
    """'off' if a running orb was asked to close, else 'on' (one was started)."""
    from grandpa.frontend.app.launch import running_pid
    from grandpa.frontend.ui.ring_native import (
        ask_running_orb_to_quit,
        orb_window_state,
    )

    state = orb_window_state()
    if state == "closing":
        # Pressed again while the last orb is still shutting down: that press
        # means "on", so wait for the old one to finish, then start a new one.
        _wait_until_gone(orb_window_state, running_pid)
        _end(running_pid("avatar"))  # still there after the wait: stuck
    elif ask_running_orb_to_quit():
        return "off"
    elif _end(running_pid("avatar")):
        # An orb without its ring window (the page ring fallback): ended.
        return "off"
    if run_here:
        # The key's own process becomes the orb: no second Python to start.
        from grandpa.frontend.cli.avatar_cmd import avatar

        avatar.main(args=[], prog_name="grandpa orb", standalone_mode=False)
        return "on"
    flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0
    # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP: the orb outlives this script.
    subprocess.Popen(  # noqa: S603 - our own interpreter and module, no shell
        _orb_command(),
        creationflags=flags,
        close_fds=True,
    )
    return "on"


def _orb_command() -> list[str]:
    """`pythonw -m grandpa orb` from source; `Grandpa.exe orb` when installed."""
    if getattr(sys, "frozen", False):
        from grandpa.frontend.app.launch import command_for

        return command_for("avatar")
    return [_windowless_python(), "-m", "grandpa", "orb"]


if __name__ == "__main__":
    # Not run_here: this process must end quickly. Windows hands the next
    # press of a shortcut's key to the process it started, if that is still
    # running, instead of running the shortcut again -- so an orb living in
    # this process could never be turned off by the same key.
    toggle()
