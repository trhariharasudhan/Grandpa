"""``grandpa config set KEY VALUE``: change one setting, keep the rest."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest
from click.testing import CliRunner

from grandpa.frontend.cli import cli


@pytest.fixture
def config_file(tmp_path: Path, monkeypatch) -> Path:
    path = tmp_path / "config.toml"
    monkeypatch.setenv("GRANDPA_CONFIG", str(path))
    return path


def _set(*args: str):
    return CliRunner().invoke(cli, ["config", "set", *args])


def test_the_file_is_made_when_missing_and_the_change_is_confirmed(config_file) -> None:
    result = _set("engine.default", "native")
    assert result.exit_code == 0
    assert "Set" in result.output and "engine.default" in result.output
    assert 'default = "native"' in config_file.read_text()


def test_other_settings_stay(config_file) -> None:
    config_file.write_text('[intelligence]\ndefault_model = "odin-brain"\n')
    assert _set("engine.default", "native").exit_code == 0
    written = config_file.read_text()
    assert "odin-brain" in written and "native" in written


@pytest.mark.parametrize(
    ("key", "value", "written"),
    [
        ("intelligence.max_tokens", "2048", "max_tokens = 2048"),
        ("intelligence.temperature", "0.9", "temperature = 0.9"),
    ],
)
def test_numbers_are_written_as_numbers(config_file, key, value, written) -> None:
    assert _set(key, value).exit_code == 0
    assert written in config_file.read_text()


def test_an_unknown_key_is_refused(config_file) -> None:
    result = _set("engine.olllama.host", "http://x:1234")
    assert result.exit_code != 0
    assert "Unknown config key" in result.output


def test_both_parts_are_needed() -> None:
    assert _set().exit_code != 0


@pytest.mark.parametrize(
    ("answer", "said"),
    [(mock.Mock(status_code=200), "reachable"), (Exception("refused"), "unreachable")],
)
def test_a_new_ollama_address_is_tried_and_saved_either_way(
    config_file, answer, said
) -> None:
    with mock.patch("grandpa.frontend.cli.config_cmd.httpx") as web:
        if isinstance(answer, Exception):
            web.get.side_effect = answer
        else:
            web.get.return_value = answer
        result = _set("engine.ollama.host", "http://192.168.1.50:11434")
    assert result.exit_code == 0
    assert said in result.output.lower()
    assert "http://192.168.1.50:11434" in config_file.read_text()
