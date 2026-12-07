"""Speech input that understands Tamil, English or a mix of both."""

from __future__ import annotations

import pytest

from grandpa.frontend.speech.faster_whisper import (
    build_transcription_options,
    whisper_language,
)
from grandpa.frontend.voice.config import _model_for_language


@pytest.mark.parametrize("setting", ["auto", "AUTO", " detect "])
def test_auto_lets_whisper_detect_the_language(setting):
    assert whisper_language(setting) is None
    assert build_transcription_options(setting)["language"] is None


def test_unset_still_means_english():
    assert whisper_language("") == "en"
    assert build_transcription_options(None)["language"] == "en"


def test_tamil_is_passed_through():
    assert build_transcription_options("ta")["language"] == "ta"


@pytest.mark.parametrize(
    ("model", "language", "used"),
    [
        ("base.en", "ta", "small"),  # English-only and too small for Tamil
        ("base.en", "auto", "small"),
        ("tiny", "ta", "small"),
        ("small.en", "auto", "small"),
        ("medium", "ta", "medium"),  # bigger is kept
        ("base.en", "en", "base.en"),  # English unchanged
        ("base.en", "", "base.en"),
        ("base.en", "fr", "base"),  # other languages: only .en dropped
    ],
)
def test_model_is_one_that_can_hear_the_language(model, language, used):
    assert _model_for_language(model, language) == used
