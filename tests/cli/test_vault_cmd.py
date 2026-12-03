"""``grandpa vault``: save, read, list and remove credentials."""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from grandpa.core.security import secret_store
from grandpa.core.security.secret_store import PlainFileBackend
from grandpa.frontend.cli.vault_cmd import _one_copy, vault


@pytest.fixture(autouse=True)
def _own_store(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Every test starts with its own empty store."""
    backend = PlainFileBackend(tmp_path / "secrets")
    monkeypatch.setattr(secret_store, "default_backend", lambda: backend)


def _vault(*args: str, typed: str | None = None):
    return CliRunner().invoke(vault, list(args), input=typed)


def test_the_commands_are_listed() -> None:
    shown = _vault("--help").output
    for command in ("set", "get", "list", "remove"):
        assert command in shown


def test_save_read_list_remove() -> None:
    assert _vault("set", "GROQ_API_KEY", "secret123").exit_code == 0
    assert "secret123" in _vault("get", "GROQ_API_KEY").output
    listed = _vault("list").output
    assert "GROQ_API_KEY" in listed and "secret123" not in listed  # names only
    assert "removed" in _vault("remove", "GROQ_API_KEY").output
    assert "Nothing saved" in _vault("get", "GROQ_API_KEY").output


def test_an_empty_vault_says_so() -> None:
    assert "empty" in _vault("list").output.lower()


def test_removing_something_not_there_is_not_an_error() -> None:
    result = _vault("remove", "NOT_THERE")
    assert result.exit_code == 0 and "Nothing saved" in result.output


def test_without_a_value_it_is_asked_for_hidden() -> None:
    assert _vault("set", "TOKEN", typed="hidden-value\n").exit_code == 0
    assert "hidden-value" in _vault("get", "TOKEN").output


def test_a_value_pasted_three_times_is_kept_once() -> None:
    key = "gsk_" + "a1" * 26
    assert _one_copy(key * 3) == key
    assert _one_copy(key) == key
    assert _one_copy("abcabd") == "abcabd"
