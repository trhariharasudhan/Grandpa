"""Starting Ollama when Grandpa needs it (grandpa.ai.runtime.ollama_service)."""

from __future__ import annotations

import pytest

from grandpa.ai.runtime import ollama_service as svc


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(svc, "_tried", False)
    monkeypatch.delenv("GRANDPA_NO_OLLAMA_AUTOSTART", raising=False)


def test_already_up_starts_nothing(monkeypatch) -> None:
    monkeypatch.setattr(svc, "ollama_up", lambda timeout=1.5: True)
    monkeypatch.setattr(svc.subprocess, "Popen", lambda *a, **k: pytest.fail("ran"))
    assert svc.start_ollama_service() == "ok"


def test_not_installed_says_so(monkeypatch) -> None:
    monkeypatch.setattr(svc, "ollama_up", lambda timeout=1.5: False)
    monkeypatch.setattr(svc.shutil, "which", lambda name: None)
    assert "isn't installed" in svc.start_ollama_service()


def test_starts_only_ollama_serve_and_waits(monkeypatch) -> None:
    calls: list[list[str]] = []
    answers = iter([False, False, True])
    monkeypatch.setattr(svc, "ollama_up", lambda timeout=1.5: next(answers))
    monkeypatch.setattr(svc.shutil, "which", lambda name: "C:/Ollama/ollama.exe")
    monkeypatch.setattr(svc.subprocess, "Popen", lambda cmd, **k: calls.append(cmd))
    monkeypatch.setattr(svc.time, "sleep", lambda s: None)
    assert svc.start_ollama_service(wait=5) == "ok"
    assert calls == [["C:/Ollama/ollama.exe", "serve"]]


def test_autostart_is_off_in_tests_and_by_env(monkeypatch) -> None:
    assert svc.autostart_allowed() is False  # PYTEST_CURRENT_TEST is set
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    assert svc.autostart_allowed() is True
    monkeypatch.setenv("GRANDPA_NO_OLLAMA_AUTOSTART", "1")
    assert svc.autostart_allowed() is False


def test_autostart_tries_once_per_process(monkeypatch) -> None:
    monkeypatch.setattr(svc, "autostart_allowed", lambda: True)
    starts: list[int] = []
    monkeypatch.setattr(
        svc, "start_ollama_service", lambda wait=20.0: starts.append(1) or "ok"
    )
    assert svc.try_autostart_once() is True
    assert svc.try_autostart_once() is False
    assert starts == [1]


def test_ollama_host_env_is_used(monkeypatch) -> None:
    monkeypatch.setenv("OLLAMA_HOST", "127.0.0.1:12345")
    assert svc._base_url() == "http://127.0.0.1:12345"
