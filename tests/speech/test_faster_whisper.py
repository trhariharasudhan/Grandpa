"""Tests for Faster-Whisper speech backend."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from grandpa.core.registry import SpeechRegistry
from grandpa.frontend.speech.faster_whisper import (
    FasterWhisperBackend,
    build_transcription_options,
    select_compute_type,
)
from grandpa.frontend.speech.vocabulary import build_initial_prompt


@pytest.fixture(autouse=True)
def _whisper_is_registered():
    SpeechRegistry.register_or_replace("faster-whisper", FasterWhisperBackend)


class _Part:
    """One stretch of transcript, as faster-whisper returns it."""

    def __init__(self, text: str, start: float = 0.0, end: float = 1.0) -> None:
        self.text, self.start, self.end = text, start, end
        self.avg_logprob, self.no_speech_prob, self.compression_ratio = -0.3, 0.1, 1.2


class _Info:
    language, language_probability, duration = "en", 0.95, 1.5


def _listening(*parts: _Part, seen: list | None = None) -> MagicMock:
    """A Whisper model that hears ``parts``; ``seen`` collects the audio paths."""

    def transcribe(path, **options):
        if seen is not None:
            seen.append(path)
        return list(parts), _Info()

    return MagicMock(transcribe=MagicMock(side_effect=transcribe))


def _backend(model: MagicMock) -> FasterWhisperBackend:
    with patch(
        "grandpa.frontend.speech.faster_whisper.WhisperModel", return_value=model
    ):
        backend = FasterWhisperBackend(model_size="base", device="cpu")
        backend._ensure_model()
    return backend


def test_words_language_and_length_come_back() -> None:
    model = _listening(_Part(" Hello"), _Part(" world", 1.0, 1.2))
    heard = _backend(model).transcribe(b"audio")
    assert heard.text == "Hello world"
    assert (heard.language, heard.duration_seconds) == ("en", 1.5)
    assert [p.text for p in heard.segments] == ["Hello", "world"]
    options = model.transcribe.call_args.kwargs
    assert options == build_transcription_options(None)
    assert options["initial_prompt"] == build_initial_prompt()  # Grandpa's app names
    assert options["condition_on_previous_text"] is False


def test_the_temporary_audio_file_is_gone_afterwards() -> None:
    seen: list[str] = []
    heard = _backend(_listening(_Part(" Hello"), seen=seen)).transcribe(b"audio")
    assert heard.text == "Hello" and seen
    assert not any(Path(path).exists() for path in seen)


def test_without_faster_whisper_it_is_not_healthy() -> None:
    with patch("grandpa.frontend.speech.faster_whisper.WhisperModel", new=None):
        assert FasterWhisperBackend(device="cpu").health() is False


def test_the_usual_audio_formats() -> None:
    assert {"wav", "mp3", "webm"} <= set(
        FasterWhisperBackend(device="cpu").supported_formats()
    )


#: The production decoding policy, pinned so drift has to be acknowledged.
#:
#: **The previous note here was wrong, and the error mattered.** It described
#: ``no_speech_threshold`` 0.6 -> 0.5 and ``log_prob_threshold`` -1.0 -> -0.85 as
#: "slightly more permissive speech gating". Both changes made it *stricter*, and
#: faster-whisper's rule is why::
#:
#:     should_skip = result.no_speech_prob > options.no_speech_threshold
#:     if (options.log_prob_threshold is not None
#:             and avg_logprob > options.log_prob_threshold):
#:         # don't skip if the logprob is high enough, despite the no_speech_prob
#:         should_skip = False
#:
#: Lowering ``no_speech_threshold`` makes *more* segments skip candidates, and
#: ``log_prob_threshold`` is the bar a segment must clear to be *rescued* -- so
#: raising it from -1.0 to -0.85 rescues fewer. Two changes believed to loosen
#: the gate both tightened it, and a user lost four rounds of voice work to it.
#:
#: Both are now faster-whisper's defaults, moved on measurement: real speech on
#: the reporting machine decoded at ``no_speech_prob`` 0.598, inside the 0.5-0.6
#: band that 0.5 puts at risk and 0.6 does not.
CANONICAL_TRANSCRIPTION_OPTIONS = {
    "beam_size": 1,
    "temperature": 0.0,
    "condition_on_previous_text": False,
    # Built from grandpa.frontend.speech.vocabulary, which the user can extend, so this
    # is composed rather than written out -- a hardcoded string here would pin
    # the default and make the setting untestable through this path.
    "initial_prompt": build_initial_prompt(),
    "vad_filter": False,
    "no_speech_threshold": 0.6,
    "compression_ratio_threshold": 2.4,
    "log_prob_threshold": -1.0,
    "language": "en",
}


def test_canonical_transcription_options_are_explicit() -> None:
    assert build_transcription_options("en") == CANONICAL_TRANSCRIPTION_OPTIONS


def test_the_thresholds_are_faster_whispers_own_defaults() -> None:
    """Undercutting the library's defaults is what discarded real speech.

    Read from the installed signature rather than written down, so a library
    upgrade that moves them shows up here instead of silently diverging.
    """
    import inspect

    from faster_whisper import WhisperModel

    parameters = inspect.signature(WhisperModel.transcribe).parameters
    options = build_transcription_options("en")
    for name in (
        "no_speech_threshold",
        "log_prob_threshold",
        "compression_ratio_threshold",
    ):
        assert options[name] == parameters[name].default, name


def test_cpu_uses_non_float16_compute_type():
    assert select_compute_type("cpu", "auto") == "int8"
    assert select_compute_type("cpu", "float16") == "int8"


def test_float16_failure_retries_with_safe_compute_type():
    mock_model = MagicMock()

    with patch(
        "grandpa.frontend.speech.faster_whisper.WhisperModel",
        side_effect=[
            ValueError(
                "Requested float16 compute type, but the target device or backend do not support efficient float16 computation."
            ),
            mock_model,
        ],
    ) as whisper_model:
        backend = FasterWhisperBackend(
            model_size="base", device="cuda", compute_type="float16"
        )

        assert backend._ensure_model() is mock_model
        assert backend._compute_type == "int8"
        assert whisper_model.call_args_list[0].kwargs["compute_type"] == "float16"
        assert whisper_model.call_args_list[1].kwargs["compute_type"] == "int8"
