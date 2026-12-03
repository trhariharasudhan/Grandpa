"""``grandpa config show``: the settings as loaded, as written, and the machine."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from grandpa.frontend.cli import cli


def _run(*args: str):
    return CliRunner().invoke(cli, ["config", "show", *args])


@pytest.fixture
def settings(tmp_path: Path) -> str:
    path = tmp_path / "config.toml"
    path.write_text(
        '[engine]\ndefault = "ollama"\n\n[intelligence]\ndefault_model = "odin-brain"\n',
        encoding="utf-8",
    )
    return str(path)


def _json_in(output: str) -> dict:
    return json.loads(output[output.index("{") :])


@pytest.mark.parametrize("view", [(), ("loaded",)])
def test_the_loaded_settings_are_shown_by_default(settings, view) -> None:
    result = _run(*view, "--path", settings)
    assert result.exit_code == 0
    assert "ollama" in result.output and "odin-brain" in result.output


def test_loaded_settings_as_json(settings) -> None:
    result = _run("loaded", "--path", settings, "--json")
    assert result.exit_code == 0
    assert _json_in(result.output)["intelligence"]["default_model"] == "odin-brain"


def test_the_file_as_written_and_as_json(settings) -> None:
    written = _run("toml", "--path", settings)
    assert written.exit_code == 0 and "[engine]" in written.output
    parsed = _run("json", "--path", settings)
    assert _json_in(parsed.output)["engine"]["default"] == "ollama"


def test_a_missing_file_is_reported_not_crashed_on(tmp_path) -> None:
    result = _run("toml", "--path", str(tmp_path / "none.toml"))
    assert result.exit_code == 0
    assert "not found" in result.output.lower()


def test_the_machine_is_described() -> None:
    result = _run("hardware")
    assert result.exit_code == 0
    assert any(word in result.output.lower() for word in ("cpu", "ram", "hardware"))


@pytest.mark.parametrize(
    "wrong", [["config", "show", "nonsense"], ["config", "loaded"]]
)
def test_a_wrong_subcommand_is_refused(wrong) -> None:
    result = CliRunner().invoke(cli, wrong)
    assert result.exit_code != 0
    assert "no such" in result.output.lower()
