"""Choosing the speech-to-text backend."""

from __future__ import annotations

from unittest.mock import patch

from grandpa.core.config import GrandpaConfig
from grandpa.frontend.speech.pick import AUTO_ORDER, get_speech_backend


class _Whisper:
    backend_id = "faster-whisper"

    def health(self) -> bool:
        return True


def test_the_named_backend_is_used() -> None:
    config = GrandpaConfig()
    config.speech.backend = "faster-whisper"
    with patch("grandpa.frontend.speech.pick.build_backend", return_value=_Whisper()):
        assert get_speech_backend(config).backend_id == "faster-whisper"


def test_an_unknown_backend_gives_none_not_an_error() -> None:
    config = GrandpaConfig()
    config.speech.backend = "nonexistent"
    assert get_speech_backend(config) is None


def test_auto_means_local_whisper() -> None:
    assert AUTO_ORDER == ("faster-whisper",)
