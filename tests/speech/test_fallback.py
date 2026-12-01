"""Unit tests for the local-only TTS backend fallback cascade."""

from __future__ import annotations

from grandpa.interface.voice.speech_output import SpeechOutputEngine
from grandpa.platform.core.config import GrandpaConfig
from grandpa.platform.core.registry import TTSRegistry


def _config(backend: str = "grandpa_voice") -> GrandpaConfig:
    config = GrandpaConfig()
    config.tts.backend = backend
    config.tts.enabled = True
    return config


def test_grandpa_voice_healthy_is_selected(monkeypatch):
    monkeypatch.setattr(TTSRegistry.get("grandpa_voice"), "health", lambda self: True)
    monkeypatch.setattr(TTSRegistry.get("kokoro"), "health", lambda self: False)
    monkeypatch.setattr("grandpa.platform.core.config.load_config", lambda: _config())

    engine = SpeechOutputEngine()

    assert engine.best_available_engine() == "grandpa_voice"








