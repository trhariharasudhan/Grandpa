"""``grandpa init``: look at the PC, write config.toml, say what to do next."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest
from click.testing import CliRunner

from grandpa.core.config import (
    HardwareInfo,
    generate_default_toml,
    generate_minimal_toml,
)
from grandpa.frontend.cli import cli
from grandpa.frontend.cli.init_cmd import _next_steps_text


@pytest.fixture
def home(tmp_path: Path):
    """Point init at a fresh ~/.grandpa; gives back the config path."""
    folder = tmp_path / ".grandpa"
    path = folder / "config.toml"
    with (
        mock.patch("grandpa.frontend.cli.init_cmd.DEFAULT_CONFIG_DIR", folder),
        mock.patch("grandpa.frontend.cli.init_cmd.DEFAULT_CONFIG_PATH", path),
    ):
        yield path


def _init(*args: str, answer: str | None = None):
    return CliRunner().invoke(cli, ["init", "--engine", "ollama", *args], input=answer)


def test_a_short_config_and_the_next_steps(home) -> None:
    result = _init("--no-download")
    assert result.exit_code == 0
    written = home.read_text()
    assert "[engine.ollama]" in written and "grandpa init --full" in written
    shown = result.output.lower()
    for step in ("getting started", "ollama serve", "grandpa chat", "grandpa doctor"):
        assert step in shown


def test_full_writes_every_section(home) -> None:
    assert _init("--full", "--no-download").exit_code == 0
    written = home.read_text()
    assert "[server]" in written and "[security]" in written


def test_an_existing_config_is_kept_unless_forced(home) -> None:
    home.parent.mkdir(parents=True)
    home.write_text("# mine\n")
    refused = _init("--no-download")
    assert refused.exit_code == 1 and "--force" in refused.output
    assert home.read_text() == "# mine\n"
    assert _init("--no-download", "--force").exit_code == 0
    assert "[engine" in home.read_text()


def test_ollama_on_another_pc_is_written_and_tried(home) -> None:
    with mock.patch("grandpa.frontend.cli.init_cmd.httpx") as web:
        web.get.side_effect = Exception("refused")
        result = _init("--host", "http://192.168.1.50:11434", "--no-download")
    assert result.exit_code == 0
    assert "http://192.168.1.50:11434" in home.read_text()
    assert "unreachable" in result.output.lower()


def test_yes_to_the_download_pulls_the_model(home) -> None:
    with mock.patch(
        "grandpa.frontend.cli.init_cmd.ollama_pull", return_value=True
    ) as pull:
        assert _init(answer="y\n").exit_code == 0
    pull.assert_called_once()


def test_an_engine_grandpa_no_longer_has_is_refused() -> None:
    result = CliRunner().invoke(cli, ["init", "--engine", "vllm", "--no-download"])
    assert result.exit_code == 2 and "Invalid value" in result.output


def test_the_next_steps_name_the_chosen_model() -> None:
    assert "ollama pull odin-brain:latest" in _next_steps_text(
        "ollama", "odin-brain:latest"
    )


@pytest.mark.parametrize("write", [generate_minimal_toml, generate_default_toml])
def test_a_remote_ollama_goes_into_either_config(write) -> None:
    assert "http://remote:11434" in write(
        HardwareInfo(), engine="ollama", host="http://remote:11434"
    )


def test_without_a_host_the_short_config_shows_where_to_put_one() -> None:
    assert "# host" in generate_minimal_toml(HardwareInfo(), engine="ollama")
