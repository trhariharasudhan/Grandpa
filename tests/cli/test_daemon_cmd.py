"""``grandpa start | stop | restart | status``: the background server."""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import click
import pytest
from click.testing import CliRunner

from grandpa.frontend.cli import cli, daemon_cmd


@pytest.fixture
def server(tmp_path: Path, monkeypatch):
    """The pid file in a temp folder, the config at 127.0.0.1:8000, and a way
    to say which process numbers are 'running'."""
    alive: set[int] = set()
    monkeypatch.setattr(daemon_cmd, "_PID_FILE", tmp_path / "server.pid")
    monkeypatch.setattr(
        daemon_cmd,
        "load_config",
        lambda: SimpleNamespace(server=SimpleNamespace(host="127.0.0.1", port=8000)),
    )
    monkeypatch.setattr(daemon_cmd, "_pid_alive", lambda pid: pid in alive)
    return SimpleNamespace(pid_file=tmp_path / "server.pid", alive=alive)


def _grandpa(*args: str):
    return CliRunner().invoke(cli, list(args))


def _running(server, pid: int, **where) -> None:
    server.alive.add(pid)
    daemon_cmd._write_pid(pid)
    daemon_cmd._write_daemon_state(
        pid=pid,
        host=where.get("host", "127.0.0.1"),
        port=where.get("port", 8000),
        engine_key="ollama",
        model_name="odin-brain",
    )


def test_start_takes_an_address() -> None:
    assert "--port" in _grandpa("start", "--help").output


def test_status_and_stop_when_nothing_runs(server) -> None:
    assert "not running" in _grandpa("status").output
    stopped = _grandpa("stop")
    assert stopped.exit_code == 1 and "not running" in stopped.output


@pytest.mark.parametrize("content", ["", "abc", "0", "-5", "4242"])
def test_a_broken_or_stale_pid_file_is_removed(server, content) -> None:
    server.pid_file.write_text(content)
    assert daemon_cmd._read_pid() is None  # 4242 is not in server.alive
    assert not server.pid_file.exists()


def test_a_live_pid_is_kept(server) -> None:
    server.alive.add(os.getpid())
    daemon_cmd._write_pid(os.getpid())
    assert daemon_cmd._read_pid() == os.getpid()


def test_status_shows_the_address_it_was_started_with(server) -> None:
    _running(server, 9999, port=18766)
    shown = _grandpa("status")
    assert shown.exit_code == 0
    assert "running" in shown.output and "9999" in shown.output
    assert "http://127.0.0.1:18766" in shown.output


def test_a_second_start_is_refused(server) -> None:
    _running(server, 42)
    result = _grandpa("start")
    assert result.exit_code != 0 and "already running" in result.output


def test_stop_ends_the_process_and_forgets_it(server, monkeypatch) -> None:
    ended: list[int] = []
    monkeypatch.setattr(daemon_cmd, "_terminate_pid", ended.append)
    _running(server, 777)
    assert _grandpa("stop").exit_code == 0
    assert ended == [777]
    assert not server.pid_file.exists()
    assert daemon_cmd._read_daemon_state() is None


def test_restart_brings_it_back_at_the_same_address(server, monkeypatch) -> None:
    started: list[dict] = []
    monkeypatch.setattr(daemon_cmd, "_terminate_pid", lambda pid: None)
    monkeypatch.setattr(
        daemon_cmd,
        "start",
        click.Command("start", callback=lambda **kw: started.append(kw)),
    )
    _running(server, 4321, port=18766)
    assert _grandpa("restart").exit_code == 0
    assert started[0]["port"] == 18766 and started[0]["model_name"] == "odin-brain"


def test_a_taken_port_is_reported_before_starting(server, monkeypatch) -> None:
    monkeypatch.setattr(daemon_cmd, "_port_in_use", lambda host, port: True)
    result = _grandpa("start")
    assert result.exit_code == 1 and "taken by another program" in result.output
