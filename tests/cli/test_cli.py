"""The ``grandpa`` command itself: entry point, help, version, the command list."""

from __future__ import annotations

import io
import sys
from unittest import mock

import click
import pytest
from click.testing import CliRunner

import grandpa
from grandpa.frontend.cli import cli, main


def _run(*args: str):
    return CliRunner().invoke(cli, list(args))


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_windows_terminals_get_utf8_output(platform) -> None:
    """Old Windows code pages (cp1252, cp950) cannot print every character;
    main() switches the streams to UTF-8 there, and nowhere else."""
    out, err = (
        mock.MagicMock(spec=io.TextIOWrapper),
        mock.MagicMock(spec=io.TextIOWrapper),
    )
    with (
        mock.patch.object(sys, "platform", platform),
        mock.patch.object(sys, "stdout", out),
        mock.patch.object(sys, "stderr", err),
        mock.patch("grandpa.frontend.cli.cli") as run,
    ):
        main()
    run.assert_called_once()
    if platform == "win32":
        out.reconfigure.assert_called_once_with(encoding="utf-8", errors="replace")
        err.reconfigure.assert_called_once_with(encoding="utf-8", errors="replace")
    else:
        out.reconfigure.assert_not_called()


def test_help_and_version() -> None:
    shown = _run("--help")
    assert shown.exit_code == 0 and "grandpa" in shown.output
    assert "_bootstrap" not in shown.output
    assert grandpa.__version__ in _run("--version").output


@pytest.mark.parametrize(
    ("group", "commands"),
    [
        ("model", ("list", "info", "pull")),
        ("memory", ("remember", "list", "delete", "recall-test")),
    ],
)
def test_command_groups_list_their_commands(group, commands) -> None:
    shown = _run(group, "--help")
    assert shown.exit_code == 0
    for name in commands:
        assert name in shown.output


def test_the_everyday_commands_are_there() -> None:
    assert {"doctor", "chat", "reminders", "start", "stop"} <= set(cli.commands)


def test_serve_without_an_engine_stops_with_a_reason() -> None:
    result = _run("serve")
    said = result.output.lower()
    assert (
        result.exit_code != 0 or "not installed" in said or "no model runtime" in said
    )


def test_a_bug_inside_a_command_is_not_hidden() -> None:
    reminders = cli.commands["reminders"]
    assert isinstance(reminders, click.Command)
    with mock.patch.object(reminders, "real_command", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError, match="boom"):
            CliRunner().invoke(cli, ["reminders", "--help"], catch_exceptions=False)
