"""``grandpa start | stop | restart | status``: Grandpa's API server in the
background.

The server runs as its own process (``grandpa serve``) with its output in
``server.log``. Two small files next to it say what is running: ``server.pid``
holds the process number, and ``server-state.json`` remembers the address,
engine and model it was started with, so ``restart`` brings it back the same.
A record whose process has gone away is treated as "not running" and removed.
"""

from __future__ import annotations

import contextlib
import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import click
import psutil
from rich.console import Console

from grandpa.core.config import DEFAULT_CONFIG_DIR, load_config

_PID_FILE = DEFAULT_CONFIG_DIR / "server.pid"
_LOG_FILE = DEFAULT_CONFIG_DIR / "server.log"

#: The server log, for other parts of Grandpa (projects, tray).
LOG_FILE = _LOG_FILE


# --- the record of the running server ------------------------------------------------


def _state_file() -> Path:
    return _PID_FILE.with_name("server-state.json")


def _read_daemon_state() -> dict[str, Any] | None:
    try:
        state = json.loads(_state_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return state if isinstance(state, dict) else None


def _write_daemon_state(
    *, pid: int, host: str, port: int, engine_key: str | None, model_name: str | None
) -> None:
    record = {
        "pid": pid,
        "host": host,
        "port": port,
        "engine": engine_key,
        "model": model_name,
        "started_at": time.time(),
    }
    target = _state_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    draft = target.with_suffix(".tmp")
    draft.write_text(json.dumps(record, indent=2), encoding="utf-8")
    draft.replace(target)  # never a half-written record


def _forget_server() -> None:
    _PID_FILE.unlink(missing_ok=True)
    _state_file().unlink(missing_ok=True)


def _daemon_endpoint(pid: int, default_host: str, default_port: int) -> tuple[str, int]:
    """Where the server with ``pid`` listens: from its record when it is that
    server's, else the configured address."""
    state = _read_daemon_state() or {}
    host, port = state.get("host"), state.get("port")
    if state.get("pid") == pid and isinstance(host, str) and isinstance(port, int):
        return host, port
    return default_host, default_port


def _pid_alive(pid: int | None) -> bool:
    """True when a process with this number is running (and not a zombie)."""
    if not pid or pid <= 0:
        return False
    try:
        process = psutil.Process(pid)
        return process.is_running() and process.status() != psutil.STATUS_ZOMBIE
    except (psutil.Error, OSError, ValueError):
        return False


def _read_pid() -> int | None:
    """The running server's process number; a stale or broken file is removed."""
    try:
        pid = int(_PID_FILE.read_text().strip())
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        pid = 0
    if _pid_alive(pid):
        return pid
    _PID_FILE.unlink(missing_ok=True)
    return None


def _write_pid(pid: int) -> None:
    _PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    _PID_FILE.write_text(str(pid))


def read_server_pid() -> int | None:
    """The running server's process number, or None."""
    return _read_pid()


def _terminate_pid(pid: int, *, grace_seconds: float = 10.0) -> None:
    """Ask the server to stop, and end it if it has not after ``grace_seconds``.
    A process that is already gone is not an error."""
    with contextlib.suppress(psutil.Error, OSError):
        process = psutil.Process(pid)
        process.terminate()
        try:
            process.wait(timeout=grace_seconds)
        except psutil.TimeoutExpired:
            process.kill()


# --- starting --------------------------------------------------------------------------


def _port_in_use(host: str, port: int) -> bool:
    """Something already answers on this address (any-address binds are
    checked on this machine)."""
    target = "127.0.0.1" if host in {"", "0.0.0.0", "::", "[::]"} else host
    try:
        with socket.create_connection((target, port), timeout=0.5):
            return True
    except OSError:
        return False


def _detached() -> dict[str, Any]:
    """Start options so the server outlives this terminal."""
    if sys.platform == "win32":
        return {
            "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP
            | subprocess.DETACHED_PROCESS
        }
    return {"start_new_session": True}


def _where(host: str, port: int) -> str:
    return f"  URL: http://{host}:{port}\n  Log: {_LOG_FILE}"


@click.group()
def daemon() -> None:
    """Grandpa's server in the background."""


@daemon.command()
@click.option("--host", default=None, help="Address to listen on.")
@click.option("--port", default=None, type=int, help="Port to listen on.")
@click.option("-e", "--engine", "engine_key", default=None, help="Model engine.")
@click.option("-m", "--model", "model_name", default=None, help="Default model.")
def start(
    host: str | None, port: int | None, engine_key: str | None, model_name: str | None
) -> None:
    """Start Grandpa's server in the background."""
    console = Console(stderr=True)
    config = load_config()
    running = _read_pid()
    if running is not None:
        where = _daemon_endpoint(
            running, host or config.server.host, port or config.server.port
        )
        console.print(
            f"[yellow]The server is already running (PID {running}).[/yellow]"
        )
        console.print(_where(*where))
        console.print("Run 'grandpa stop' first, or 'grandpa restart'.")
        sys.exit(1)

    bind_host, bind_port = host or config.server.host, port or config.server.port
    if _port_in_use(bind_host, bind_port):
        console.print(
            f"[red]Port {bind_port} on {bind_host} is taken by another program.[/red]\n"
            "  Close that program, or pick another port with --port."
        )
        sys.exit(1)

    command = [sys.executable, "-m", "grandpa.frontend.cli", "serve"]
    for flag, value in (
        ("--host", host),
        ("--port", port),
        ("--engine", engine_key),
        ("--model", model_name),
    ):
        if value:
            command += [flag, str(value)]
    _LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(_LOG_FILE, "a") as log:
        server = subprocess.Popen(command, stdout=log, stderr=log, **_detached())
    _write_pid(server.pid)
    _write_daemon_state(
        pid=server.pid,
        host=bind_host,
        port=bind_port,
        engine_key=engine_key,
        model_name=model_name,
    )
    console.print(f"[green]Grandpa's server is running[/green] (PID {server.pid})")
    console.print(_where(bind_host, bind_port))


@daemon.command()
def stop() -> None:
    """Stop the background server."""
    console = Console(stderr=True)
    pid = _read_pid()
    if pid is None:
        console.print("[yellow]The server is not running.[/yellow]")
        sys.exit(1)
    _terminate_pid(pid)
    _forget_server()
    console.print(f"[green]Server stopped[/green] (PID {pid}).")


@daemon.command()
@click.pass_context
def restart(ctx: click.Context) -> None:
    """Stop the server and start it again with the same settings."""
    pid = _read_pid()
    before = (_read_daemon_state() or {}) if pid is not None else {}
    if pid is not None:
        Console(stderr=True).print(f"Stopping the server (PID {pid})...")
        ctx.invoke(stop)
    ctx.invoke(
        start,
        host=before.get("host"),
        port=before.get("port"),
        engine_key=before.get("engine"),
        model_name=before.get("model"),
    )


def _running_for(pid: int) -> str:
    with contextlib.suppress(psutil.Error, OSError):
        seconds = int(time.time() - psutil.Process(pid).create_time())
        return f"\n  Up for: {seconds // 3600}h {seconds // 60 % 60}m {seconds % 60}s"
    return ""


@daemon.command()
def status() -> None:
    """Is the background server running, and where?"""
    console = Console(stderr=True)
    pid = _read_pid()
    if pid is None:
        console.print("[yellow]The server is not running.[/yellow]")
        return
    config = load_config()
    where = _daemon_endpoint(pid, config.server.host, config.server.port)
    console.print(
        f"[green]The server is running[/green] (PID {pid}){_running_for(pid)}"
    )
    console.print(_where(*where))


__all__ = [
    "daemon",
    "start",
    "stop",
    "restart",
    "status",
    "LOG_FILE",
    "read_server_pid",
]
