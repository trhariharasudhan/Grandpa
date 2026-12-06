"""The Rust module's status says why it is not in use, in plain words."""

from __future__ import annotations

import builtins
import importlib

import pytest

from grandpa.core import native

pytestmark = pytest.mark.core


def _reload_with_import_error(monkeypatch, error: BaseException):
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "grandpa_native":
            raise error
        return real_import(name, *args, **kwargs)

    monkeypatch.delenv("GRANDPA_NO_NATIVE", raising=False)
    monkeypatch.setattr(builtins, "__import__", fake_import)
    return importlib.reload(native)


def test_missing_module_says_not_installed(monkeypatch):
    mod = _reload_with_import_error(monkeypatch, ModuleNotFoundError("grandpa_native"))
    assert mod.AVAILABLE is False
    assert "not installed" in mod.status()


def test_smart_app_control_block_is_named(monkeypatch):
    error = ImportError(
        "DLL load failed while importing grandpa_native: "
        "An Application Control policy has blocked this file."
    )
    mod = _reload_with_import_error(monkeypatch, error)
    assert mod.AVAILABLE is False
    assert "Smart App Control" in mod.status()


def test_env_switch_turns_it_off(monkeypatch):
    monkeypatch.setenv("GRANDPA_NO_NATIVE", "1")
    mod = importlib.reload(native)
    assert mod.AVAILABLE is False
    assert "GRANDPA_NO_NATIVE" in mod.status()


@pytest.fixture(autouse=True)
def _restore(monkeypatch):
    yield
    monkeypatch.undo()
    importlib.reload(native)
