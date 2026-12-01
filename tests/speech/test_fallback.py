"""Unit tests for the local-only TTS backend fallback cascade."""

from __future__ import annotations

from grandpa.core.config import GrandpaConfig
from grandpa.core.registry import TTSRegistry
from grandpa.frontend.speech.grandpa_voice_tts import GrandpaVoiceTTSBackend
from grandpa.frontend.voice.speech_output import SpeechOutputEngine


def _config(backend: str = "grandpa_voice") -> GrandpaConfig:
    config = GrandpaConfig()
    config.tts.backend = backend
    config.tts.enabled = True
    return config


def test_grandpa_voice_healthy_is_selected(monkeypatch):
    # The shared fixture empties the registries before each test.
    TTSRegistry.register_or_replace("grandpa_voice", GrandpaVoiceTTSBackend)
    monkeypatch.setattr(GrandpaVoiceTTSBackend, "health", lambda self: True)
    monkeypatch.setattr("grandpa.core.config.load_config", lambda: _config())

    engine = SpeechOutputEngine()

    assert engine.best_available_engine() == "grandpa_voice"
