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


def toggle(*, run_here: bool = False) -> str:
    """'off' if a running orb was asked to close, else 'on' (one was started)."""
    from grandpa.frontend.app.launch import running_pid
    from grandpa.frontend.ui.ring_native import ask_running_orb_to_quit

    if ask_running_orb_to_quit():
        return "off"
    pid = running_pid("avatar")
    if pid is not None:
        # An orb without its ring window (the page ring fallback): end it.
        try:
            import psutil

            psutil.Process(pid).terminate()
        except Exception:  # noqa: BLE001 - already gone
            pass
        return "off"
    if run_here:
        # The key's own process becomes the orb: no second Python to start.
        from grandpa.frontend.cli.avatar_cmd import avatar

        avatar.main(args=[], prog_name="grandpa orb", standalone_mode=False)
        return "on"
    flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0
    # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP: the orb outlives this script.
    subprocess.Popen(  # noqa: S603 - our own interpreter and module, no shell
        [_windowless_python(), "-m", "grandpa", "orb"],
        creationflags=flags,
        close_fds=True,
    )
    return "on"


if __name__ == "__main__":
    # Not run_here: this process must end quickly. Windows hands the next
    # press of a shortcut's key to the process it started, if that is still
    # running, instead of running the shortcut again -- so an orb living in
    # this process could never be turned off by the same key.
    toggle()
