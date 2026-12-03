"""``grandpa model list`` and ``grandpa model info``."""

from __future__ import annotations

import importlib
import json
from unittest import mock

import pytest
from click.testing import CliRunner

from grandpa.core.config import GrandpaConfig
from grandpa.frontend.cli import cli

model_cmd = importlib.import_module("grandpa.frontend.cli.model")


@pytest.fixture
def ollama_has(monkeypatch):
    """Pretend Ollama is up with the given models (none: Ollama is down)."""

    def setup(*models: str) -> None:
        engine = mock.MagicMock(health=lambda: True, list_models=lambda: list(models))
        monkeypatch.setattr(model_cmd, "load_config", lambda: GrandpaConfig())
        monkeypatch.setattr(
            model_cmd,
            "discover_engines",
            lambda c: [("ollama", engine)] if models else [],
        )
        monkeypatch.setattr(
            model_cmd, "discover_models", lambda e: {"ollama": list(models)}
        )

    return setup


def _model(*args: str):
    return CliRunner().invoke(cli, ["model", *args])


def test_the_list_shows_what_ollama_has(ollama_has) -> None:
    ollama_has("odin-brain:latest", "odin-mini:latest")
    shown = _model("list")
    assert shown.exit_code == 0 and "2 installed" in shown.output


def test_only_models_ollama_reports_count_as_installed(ollama_has) -> None:
    ollama_has("odin-brain:latest")
    shown = _model("list", "--json")
    rows = json.loads(shown.output[shown.output.index("[") :])
    assert {r["model_id"] for r in rows if r["installed"]} == {"odin-brain:latest"}
    assert len(rows) > 1  # the built-in list is still shown, as not installed
    assert model_cmd._is_installed("odin-brain", {"odin-brain:latest"})
    assert not model_cmd._is_installed("odin-mini", {"odin-brain:latest"})


def test_ollama_down_is_said_plainly(ollama_has) -> None:
    ollama_has()
    shown = _model("list")
    assert shown.exit_code == 0 and "No inference engines are running" in shown.output


def test_info_on_a_known_and_an_unknown_model(ollama_has) -> None:
    ollama_has()
    assert "Qwen3 8B" in _model("info", "qwen3:8b").output
    missing = _model("info", "no-such-model")
    assert missing.exit_code != 0 and "No model called" in missing.output
