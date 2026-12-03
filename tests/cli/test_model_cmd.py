"""Tests for ``Grandpa model`` subcommands."""

from __future__ import annotations

import importlib
from unittest import mock

from click.testing import CliRunner

from grandpa.core.config import GrandpaConfig
from grandpa.frontend.cli import cli

# Import the actual module (not the Click group attribute)
_model_mod = importlib.import_module("grandpa.frontend.cli.model")


def _mock_engine():
    """Create a mock engine with list_models and health."""
    engine = mock.MagicMock()
    engine.engine_id = "mock"
    engine.health.return_value = True
    engine.list_models.return_value = ["model-a", "model-b"]
    return engine


class TestModelList:
    def test_list_from_mock_engine(self, monkeypatch) -> None:
        cfg = GrandpaConfig()
        monkeypatch.setattr(_model_mod, "load_config", lambda: cfg)
        fake = _mock_engine()
        monkeypatch.setattr(
            _model_mod,
            "discover_engines",
            lambda c: [("mock", fake)],
        )
        monkeypatch.setattr(
            _model_mod,
            "discover_models",
            lambda e: {"mock": ["model-a", "model-b"]},
        )
        result = CliRunner().invoke(cli, ["model", "list"])
        assert result.exit_code == 0
        assert "model-a" in result.output

    def test_list_marks_only_engine_reported_models_installed(
        self, monkeypatch
    ) -> None:
        """Catalog entries used to show as "available" whether installed or not."""
        import json

        cfg = GrandpaConfig()
        monkeypatch.setattr(_model_mod, "load_config", lambda: cfg)
        fake = _mock_engine()
        monkeypatch.setattr(_model_mod, "discover_engines", lambda c: [("mock", fake)])
        monkeypatch.setattr(
            _model_mod, "discover_models", lambda e: {"mock": ["model-a:latest"]}
        )

        result = CliRunner().invoke(cli, ["model", "list", "--json"])

        assert result.exit_code == 0, result.output
        rows = json.loads(result.output[result.output.index("[") :])
        installed = {row["model_id"] for row in rows if row["installed"]}
        assert installed == {"model-a:latest"}
        assert len(rows) > 1, "catalog entries should still be listed"
        assert _model_mod._is_installed("model-a", {"model-a:latest"})
        assert not _model_mod._is_installed("model-b", {"model-a:latest"})

    def test_no_engines_message(self, monkeypatch) -> None:
        cfg = GrandpaConfig()
        monkeypatch.setattr(_model_mod, "load_config", lambda: cfg)
        monkeypatch.setattr(_model_mod, "discover_engines", lambda c: [])
        result = CliRunner().invoke(cli, ["model", "list"])
        assert result.exit_code == 0
        assert "No inference engines are running" in result.output


class TestModelInfo:
    def test_info_known_model(self, monkeypatch) -> None:
        cfg = GrandpaConfig()
        monkeypatch.setattr(_model_mod, "load_config", lambda: cfg)
        monkeypatch.setattr(_model_mod, "discover_engines", lambda c: [])
        monkeypatch.setattr(_model_mod, "discover_models", lambda e: {})
        result = CliRunner().invoke(cli, ["model", "info", "qwen3:8b"])
        assert result.exit_code == 0
        assert "Qwen3 8B" in result.output

    def test_unknown_model_not_found(self, monkeypatch) -> None:
        cfg = GrandpaConfig()
        monkeypatch.setattr(_model_mod, "load_config", lambda: cfg)
        monkeypatch.setattr(_model_mod, "discover_engines", lambda c: [])
        monkeypatch.setattr(_model_mod, "discover_models", lambda e: {})
        result = CliRunner().invoke(cli, ["model", "info", "nonexistent-model"])
        assert result.exit_code != 0
