"""Start the local Ollama server when Grandpa needs it and it is not up.

Grandpa's terminal, app, orb and background server all look for a model
engine at start. At Windows sign-in Grandpa often starts before Ollama does,
so the engine lookup used to fall through to a cloud engine (or fail). This
module starts ``ollama serve`` hidden, once per process, and waits for it.

Only the fixed ``ollama serve`` command is run, from the installed Ollama.
Set ``GRANDPA_NO_OLLAMA_AUTOSTART=1`` to turn this off.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import threading
import time

logger = logging.getLogger(__name__)

DEFAULT_URL = "http://127.0.0.1:11434"
_tried = False
_lock = threading.Lock()


def _base_url() -> str:
    host = os.environ.get("OLLAMA_HOST", "").strip()
    if not host:
        return DEFAULT_URL
    if not host.startswith(("http://", "https://")):
        host = "http://" + host
    return host.rstrip("/")


def ollama_up(timeout: float = 1.5) -> bool:
    """True when an Ollama server answers on this PC."""
    try:
        import httpx

        return httpx.get(_base_url() + "/api/tags", timeout=timeout).status_code == 200
    except Exception:  # noqa: BLE001 - any failure means "not up"
        return False


def start_ollama_service(wait: float = 25.0) -> str:
    """Start ``ollama serve`` (hidden, detached) and wait until it answers.

    Returns "ok" when Ollama answers (or already did); otherwise what went
    wrong, in plain words for the user.
    """
    if ollama_up():
        return "ok"
    exe = shutil.which("ollama")
    if not exe:
        return (
            "The Odin Engine's model runtime (Ollama) isn't installed. "
            "Run the Grandpa installer again, or get it from ollama.com, then press Retry."
        )
    flags = 0
    if sys.platform == "win32":
        flags = 0x00000008 | 0x00000200 | 0x08000000  # detached, new group, no window
    try:
        subprocess.Popen(
            [exe, "serve"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=flags,
        )
    except OSError as exc:
        return f"Couldn't start the Odin Engine: {exc}"
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if ollama_up():
            logger.info("Started Ollama for Grandpa.")
            return "ok"
        time.sleep(0.5)
    return "The Odin Engine didn't answer in time. Press Retry in a moment."


def autostart_allowed() -> bool:
    """Whether an engine lookup may start Ollama on its own."""
    if os.environ.get("GRANDPA_NO_OLLAMA_AUTOSTART", "").strip() not in ("", "0"):
        return False
    # Never during the test suite: a test must not start real programs.
    return "PYTEST_CURRENT_TEST" not in os.environ


def try_autostart_once(wait: float = 20.0) -> bool:
    """Start Ollama at most once per process; True when it is up afterwards."""
    global _tried
    if not autostart_allowed():
        return False
    with _lock:
        if _tried:
            return False
        _tried = True
    return start_ollama_service(wait=wait) == "ok"


__all__ = [
    "autostart_allowed",
    "ollama_up",
    "start_ollama_service",
    "try_autostart_once",
]
