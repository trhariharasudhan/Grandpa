"""Tests for the ``Grandpa vault`` CLI commands."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest
from click.testing import CliRunner

from grandpa.core.security import secret_store
from grandpa.core.security.secret_store import PlainFileBackend
from grandpa.frontend.cli.vault_cmd import vault


@pytest.fixture(autouse=True)
def _isolated_store(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Each test gets its own empty store; the shared test home is not used."""
    backend = PlainFileBackend(tmp_path / "secrets")
    monkeypatch.setattr(secret_store, "default_backend", lambda: backend)


class TestVaultCmd:
    def test_vault_group_help(self) -> None:
        result = CliRunner().invoke(vault, ["--help"])
        assert result.exit_code == 0
        assert "set" in result.output
        assert "get" in result.output
        assert "list" in result.output
        assert "remove" in result.output

    def test_vault_set_help(self) -> None:
        result = CliRunner().invoke(vault, ["set", "--help"])
        assert result.exit_code == 0

    def test_vault_get_help(self) -> None:
        result = CliRunner().invoke(vault, ["get", "--help"])
        assert result.exit_code == 0

    def test_vault_list_empty(self) -> None:
        with mock.patch(
            "grandpa.frontend.cli.vault_cmd._VAULT_FILE",
            Path("/nonexistent/vault.enc"),
        ):
            result = CliRunner().invoke(vault, ["list"])
            assert result.exit_code == 0
            assert "empty" in result.output.lower()

    def test_vault_roundtrip(self, tmp_path: Path) -> None:
        pytest.importorskip("cryptography")

        vault_file = tmp_path / "vault.enc"
        key_file = tmp_path / ".vault_key"

        with (
            mock.patch("grandpa.frontend.cli.vault_cmd._VAULT_FILE", vault_file),
            mock.patch("grandpa.frontend.cli.vault_cmd._VAULT_KEY_FILE", key_file),
            mock.patch(
                "grandpa.frontend.cli.vault_cmd.DEFAULT_CONFIG_DIR",
                tmp_path,
            ),
        ):
            runner = CliRunner()

            # Set a credential
            result = runner.invoke(vault, ["set", "MY_API_KEY", "secret123"])
            assert result.exit_code == 0

            # Get it back
            result = runner.invoke(vault, ["get", "MY_API_KEY"])
            assert result.exit_code == 0
            assert "secret123" in result.output

    def test_vault_remove_not_found(self) -> None:
        with mock.patch(
            "grandpa.frontend.cli.vault_cmd._VAULT_FILE",
            Path("/nonexistent/vault.enc"),
        ):
            result = CliRunner().invoke(vault, ["remove", "nonexistent"])
            assert result.exit_code == 0
            assert "not found" in result.output.lower()


def test_a_value_pasted_three_times_is_kept_once() -> None:
    from grandpa.frontend.cli.vault_cmd import _one_copy

    key = "gsk_" + "a1" * 26
    assert _one_copy(key * 3) == key
    assert _one_copy(key) == key
    assert _one_copy("abcabd") == "abcabd"
