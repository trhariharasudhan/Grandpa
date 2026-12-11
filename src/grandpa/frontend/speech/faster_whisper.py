"""Faster-Whisper speech-to-text backend (local, CTranslate2-based)."""

from __future__ import annotations

import logging
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional

from grandpa.core.registry import SpeechRegistry
from grandpa.frontend.speech.contracts import (
    Segment,
    SpeechBackend,
    TranscriptionResult,
)
from grandpa.frontend.speech.vocabulary import build_initial_prompt

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FasterWhisperDiagnostics:
    """Details from the latest canonical Faster-Whisper invocation."""

    model: str
    options: dict[str, Any]
    decoded_duration_seconds: float
    language: str | None
    language_probability: float | None
    segments: tuple[dict[str, Any], ...]

    #: Why the transcript came back empty, when it did. An empty transcript used
    #: to be indistinguishable from the four different things that cause one,
    #: and the only trace was a logger.info with no file handler unless
    #: --verbose, so a live failure left nothing to read.
    #:
    #: "no_segments"         Whisper decoded nothing at all.
    #: "segments_filtered"   it decoded segments and the confidence filter
    #:                       dropped every one.
    #: "repetition_filtered" it decoded a degenerate loop.
    #: ""                    the transcript is not empty.
    empty_reason: str = ""
    segments_dropped: int = 0
    trusted_audio: bool = False


try:
    from faster_whisper import WhisperModel
except ImportError:
    WhisperModel = None  # type: ignore[assignment, misc]


def model_cache_dir() -> str:
    """Where Whisper model weights are downloaded and cached.

    Built without ``download_root``, ``WhisperModel`` falls back to the
    huggingface_hub default -- ``~/.cache/huggingface`` -- which is outside
    ``GRANDPA_HOME``. That put a several-hundred-megabyte download in a real user
    directory on first use, and made the write guard the only thing standing
    between the test suite and the same download: a guard that a
    ``real_writes`` marker is meant to be able to lift, at which point the
    download lands in the developer's own home.

    Resolving it here, from ``GRANDPA_HOME``, fixes it by construction instead.
    Read at call time rather than at import, for the reason recorded on
    ``config._in_config_dir``: an import-time constant is evaluated before
    anything has set ``GRANDPA_HOME``.
    """
    home = Path(os.environ.get("GRANDPA_HOME", Path.home() / ".grandpa")).expanduser()
    return str(home / "models" / "faster-whisper")


@SpeechRegistry.register("faster-whisper")
class FasterWhisperBackend(SpeechBackend):
    """Local speech-to-text using Faster-Whisper (CTranslate2)."""

    backend_id = "faster-whisper"

    def __init__(
        self, model_size: str = "base", device: str = "auto", compute_type: str = "auto"
    ) -> None:
        self._model_size = model_size
        self._device = device
        self._compute_type = select_compute_type(device, compute_type)
        self._model: Optional[WhisperModel] = None
        self.last_diagnostics: FasterWhisperDiagnostics | None = None

    def _ensure_model(self) -> WhisperModel:
        """Load Whisper the first time it is needed. A compute type the
        machine cannot do (float16 on most CPUs) falls back to the next one."""
        if self._model is not None:
            return self._model
        if WhisperModel is None:
            raise ImportError(
                "Speech recognition needs faster-whisper: uv sync --extra speech"
            )
        refused: Exception | None = None
        for kind in _compute_type_candidates(self._device, self._compute_type):
            try:
                self._model = WhisperModel(
                    self._model_size,
                    device=self._device,
                    compute_type=kind,
                    download_root=model_cache_dir(),
                )
            except ValueError as exc:
                if not _is_float16_unsupported_error(exc):
                    raise
                refused = exc
                continue
            self._compute_type = kind
            return self._model
        raise refused or RuntimeError("Whisper could not be loaded")

    def transcribe(
        self,
        audio: bytes,
        *,
        format: str = "wav",
        language: Optional[str] = None,
        trust_audio: bool = False,
    ) -> TranscriptionResult:
        """Words in ``audio`` (bytes of a ``format`` file)."""
        held = _write_closed_temp_audio(audio, "." + format.lstrip("."))
        try:
            return self.transcribe_file(
                held, language=language, trust_audio=trust_audio
            )
        finally:
            _delete_temp_audio(held)

    def transcribe_file(
        self,
        path: str | Path,
        *,
        language: str | None = None,
        trust_audio: bool = False,
    ) -> TranscriptionResult:
        """Words in the audio file at ``path``.

        Whisper's own thresholds decide which parts count; see
        :func:`segments_whisper_kept`. Two kinds of text are thrown away as
        "nothing heard": the same phrase looping, and stock captions Whisper
        writes for near-silence ("You can find the link in the description
        box below" -- Captain never said it).
        """
        options = build_transcription_options(language, trust_audio=trust_audio)
        if english_only_model(self._model_size) and options.get("language") != "en":
            # small.en / base.en know only English: asked for Tamil (or to
            # detect) they write English speech out as broken Tamil script.
            logger.warning(
                "Model %s is English-only; using English (set [speech] model to "
                "'small' for Tamil).",
                self._model_size,
            )
            options["language"] = "en"
        model = self._ensure_model()
        if options.get("language") is None:
            # "auto": Grandpa's users speak English, Tamil or a mix, so the
            # choice is only between those two (see choose_language).
            options["language"] = self._english_or_tamil(model, path)
        found, info = model.transcribe(str(path), **options)
        every = list(found)
        kept, dropped = segments_whisper_kept(every)
        text = "".join(part.text for part in kept).strip()
        noise = bool(text) and (
            _is_hallucinated_repetition(text) or is_stock_whisper_phrase(text)
        )
        if noise:
            logger.info("Not speech, ignored: %r", text)
            text, kept = "", []

        def info_of(name: str, default: Any = None) -> Any:
            return getattr(info, name, default)

        self.last_diagnostics = FasterWhisperDiagnostics(
            model=self._model_size,
            options=options,
            decoded_duration_seconds=float(info_of("duration", 0.0) or 0.0),
            language=info_of("language"),
            language_probability=info_of("language_probability"),
            segments=tuple(_segment_facts(part) for part in every),
            empty_reason=_empty_reason(text, every, dropped, noise),
            segments_dropped=dropped,
            trusted_audio=trust_audio,
        )
        return TranscriptionResult(
            text=text,
            language=info_of("language"),
            confidence=info_of("language_probability"),
            duration_seconds=info_of("duration", 0.0),
            segments=[Segment(p.text.strip(), p.start, p.end, None) for p in kept],
        )

    def _english_or_tamil(self, model: Any, path: str | Path) -> str:
        try:
            from faster_whisper import decode_audio

            audio = decode_audio(str(path), sampling_rate=16000)
            _lang, _prob, every = model.detect_language(audio)
            return choose_language(dict(every or ()))
        except Exception:  # noqa: BLE001 - older faster-whisper or odd audio
            logger.debug("language check failed; using English", exc_info=True)
            return "en"

    def health(self) -> bool:
        """Check if model is loaded or loadable."""
        if self._model is not None:
            return True
        return WhisperModel is not None

    def supported_formats(self) -> List[str]:
        """Supported audio formats (same as ffmpeg/Whisper)."""
        return ["wav", "mp3", "m4a", "ogg", "flac", "webm"]


def _segment_facts(part: Any) -> dict[str, Any]:
    """What Whisper said about one stretch of audio, for the diagnostics."""
    return {
        "start": float(getattr(part, "start", 0.0)),
        "end": float(getattr(part, "end", 0.0)),
        "text": str(getattr(part, "text", "")).strip(),
        "no_speech_probability": _numeric_or_none(
            getattr(part, "no_speech_prob", None)
        ),
        "average_log_probability": _numeric_or_none(getattr(part, "avg_logprob", None)),
        "compression_ratio": _numeric_or_none(getattr(part, "compression_ratio", None)),
    }


def select_compute_type(device: str = "auto", compute_type: str = "auto") -> str:
    """Choose a safe faster-whisper compute type for the requested device."""

    requested = (compute_type or "auto").strip().lower()
    selected_device = (device or "auto").strip().lower()
    if requested not in {"", "auto", "default"}:
        if requested == "float16" and selected_device in {"auto", "cpu"}:
            return "int8"
        return requested
    if selected_device in {"cuda", "gpu"}:
        return "float16"
    return "int8"


def build_transcription_options(
    language: str | None = None,
    *,
    trust_audio: bool = False,
    vocabulary: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Return the single production decoding policy used for local STT.

    ``trust_audio`` is for audio whose provenance already answers the question
    these thresholds exist to ask. Push-to-talk is the case: the user held a key
    down for the duration of the utterance, so "is there speech here" has been
    settled by a person and Whisper suppressing the decode on its own estimate
    can only be wrong.

    Each threshold is set to ``None``, which is how faster-whisper disables the
    corresponding check -- all three are ``Optional[float]`` in 1.2.1. Nothing
    else changes, so the decode itself is identical; only the three places it
    could discard its own output are removed.
    """

    options: dict[str, Any] = {
        "beam_size": 1,
        "temperature": 0.0,
        "condition_on_previous_text": False,
        # The application names Grandpa controls, plus whatever words the user
        # added. "Hari" decoded as "Harry" -- a confident, plausible, wrong
        # decode that no threshold can fix, because biasing the decoder is the
        # only mechanism that addresses it. See grandpa.frontend.speech.vocabulary.
        "initial_prompt": build_initial_prompt(vocabulary),
        "vad_filter": False,
        # faster-whisper's own defaults, which these used to undercut at 0.5 and
        # -0.85. Both were moved on measurement, not preference.
        #
        # no_speech_threshold 0.5 -> 0.6. Real speech on this machine measured
        # no_speech_prob 0.598 -- inside the 0.5-0.6 band. At 0.5 that segment
        # became a skip candidate and survived only because the log-probability
        # rescue fired; at 0.6 it is never a candidate at all. Depending on a
        # rescue for speech the default would not have questioned is the worse
        # position of the two.
        #
        # log_prob_threshold -0.85 -> -1.0. In Whisper's rule this value is the
        # *rescue* bar, not a floor: a segment above it is kept despite a high
        # no_speech_prob. So -0.85 rescued strictly less than the default did.
        # Nothing measured here argues for suppressing more, and one capture
        # needed the rescue to survive at all.
        #
        # compression_ratio_threshold stays at 2.4, which is already the
        # default, and is the mechanism that catches degenerate loops.
        # Trusted audio is permissive, not open.
        #
        # These were None under trust_audio, which disabled suppression
        # entirely. That was right about real speech -- a live capture decoded
        # at no_speech_prob 0.598 and was being discarded -- and wrong about
        # audio with nothing in it. With nothing to suppress a decode, the
        # decoder free-runs on its only remaining prior, the initial_prompt, and
        # a hold that captured no usable speech invents text. Measured on
        # no-evidence clips (digital silence, and room noise at 40, 90 and 150
        # RMS for 6 to 12 seconds):
        #
        #     fully open      base.en 'The'      small.en 'I'm going to show
        #                                        you how to do it.'
        #     0.80 + rescue   base.en ''         small.en '' (4 of 5)
        #
        # and on real speech degraded to the reported conditions, every
        # candidate from 0.99 down to 0.60 kept all six phrases -- so a guard
        # here costs nothing. 0.80 is above faster-whisper's own 0.6 default, so
        # this is still more permissive than the automatic path, and the
        # log-probability rescue stays in force: a confident decode is kept
        # however high its no-speech probability, which is the property the
        # live 0.598 capture needed.
        "no_speech_threshold": 0.80 if trust_audio else 0.6,
        # Left open deliberately. This threshold only selects a higher
        # temperature to retry at, and ``temperature`` here is the scalar 0.0
        # with no ladder to climb, so setting it would change nothing. The
        # defence against a degenerate loop is _is_hallucinated_repetition.
        "compression_ratio_threshold": None if trust_audio else 2.4,
        "log_prob_threshold": -1.0,
        # "auto" lets Whisper pick the language per utterance: Tamil, English
        # or a mix (Thanglish) in one setting. Empty still means English.
        "language": whisper_language(language),
    }
    return options


#: How sure Whisper must be of Tamil, against English, before Tamil is used.
#: Whisper's own guess picks Tamil for plenty of Indian-accented English (live
#: on the laptop, "Can you see my screen?" came back in Tamil script), so
#: Tamil has to win clearly; otherwise the phrase is read as English.
TAMIL_MIN_SHARE = 0.75


def english_only_model(model_size: str) -> bool:
    """True for Whisper's English-only models ('small.en', 'base.en', ...)."""
    return str(model_size or "").strip().lower().endswith(".en")


def choose_language(probabilities: dict[str, float]) -> str:
    """'ta' only when Tamil clearly beats English, else 'en'.

    ``probabilities`` maps Whisper language codes to its probabilities. Only
    English and Tamil are compared (other languages' scores are ignored:
    Grandpa listens for those two), as Tamil's share of the pair.
    """
    english = float(probabilities.get("en", 0.0) or 0.0)
    tamil = float(probabilities.get("ta", 0.0) or 0.0)
    if tamil <= 0.0:
        return "en"
    share = tamil / (tamil + english)
    return "ta" if share >= TAMIL_MIN_SHARE else "en"


#: Settings words that mean "detect the language each time".
AUTO_LANGUAGE = frozenset({"auto", "detect", "any", "multi"})


def whisper_language(language: str | None) -> str | None:
    """The language code for Whisper: None to detect, "en" when unset."""
    code = (language or "").strip().lower()
    if code in AUTO_LANGUAGE:
        return None
    return code or "en"


def segments_whisper_kept(segments_list: list[Any]) -> tuple[list[Any], int]:
    """Every segment Whisper returned. Nothing is second-guessed here.

    This function is where a post-decode confidence filter used to live, and it
    is kept as a named no-op because removing it was a deliberate reversal and
    the reason belongs somewhere a reader will find it.

    The filter dropped any segment with ``no_speech_prob > 0.45`` **or**
    ``avg_logprob < -0.85``. That was described, including by me, as merely a
    stricter copy of the thresholds handed to Whisper. It was not. The two rules
    have different shapes, and faster-whisper 1.2.1's transcribe.py is explicit
    about its own::

        should_skip = result.no_speech_prob > options.no_speech_threshold
        if (options.log_prob_threshold is not None
                and avg_logprob > options.log_prob_threshold):
            # don't skip if the logprob is high enough, despite the no_speech_prob
            should_skip = False

    Whisper skips a segment only when ``no_speech_prob`` is high **and** the
    decode was not confident: a confident decode is explicitly *rescued* from a
    high no-speech probability. The filter here was an ``or`` with no rescue, so
    a high ``no_speech_prob`` condemned a segment however well it had decoded.
    Not stricter -- inverted.

    That is exactly what the live evidence showed. Whisper decoded ``' Hello.'``
    at ``no_speech_prob=0.598``, which is above the 0.5 it was given, and kept it
    because the log probability cleared the rescue bar. The filter then threw it
    away for being above 0.45. Two neighbouring captures at speech RMS 262.7 and
    268.3, 2.10s and 1.30s of voiced audio, came back as "I could not
    understand" from the same cause. Push-to-talk, which already bypassed this
    filter, transcribed the same voice on the same microphone in the same
    session.

    Whisper's thresholds stay. The repetition filter stays, because it judges a
    decoder failure mode -- a hundred words of "new, new, new" -- rather than
    whether speech happened.
    """
    return list(segments_list), 0


def _empty_reason(
    text: str, segments_list: list[Any], dropped: int, repetition_filtered: bool
) -> str:
    """Name which of the four causes produced an empty transcript."""
    if text:
        return ""
    if repetition_filtered:
        return "repetition_filtered"
    if not segments_list:
        return "no_segments"
    if dropped:
        return "segments_filtered"
    # Whisper returned segments whose text was blank or whitespace.
    return "no_segments"


def _numeric_or_none(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


def _compute_type_candidates(device: str, compute_type: str) -> list[str]:
    primary = select_compute_type(device, compute_type)
    candidates = [primary]
    for fallback in ("int8", "float32"):
        if fallback not in candidates:
            candidates.append(fallback)
    return candidates


def _is_float16_unsupported_error(exc: ValueError) -> bool:
    message = str(exc).lower()
    return "float16" in message and ("support" in message or "efficient" in message)


def _write_closed_temp_audio(audio: bytes, suffix: str) -> str:
    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as tmp:
            tmp.write(audio)
    except Exception:
        _delete_temp_audio(path)
        raise
    return path


def _delete_temp_audio(path: str) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


#: How many times a phrase must repeat before it is a loop rather than a person.
#:
#: This was 3, and 3 is what a person does when nothing is responding. It
#: discarded "Hello Grandpa. Hello Grandpa. Hello Grandpa." -- a correctly decoded
#: microphone test at no_speech_prob 0.4335 -- and reported "I could not
#: understand the audio."
#:
#: An earlier version of this note called 0.4335 "well inside every confidence
#: gate". It is not: the segment filter above cuts at 0.45, so correctly decoded
#: speech from this microphone passed by 0.0165. That margin is the measurement
#: that matters here. Speech on this device sits right at the boundary, so the
#: filter drops real sentences whenever it drifts the wrong side of it -- which
#: is why trusted audio skips it rather than having the number retuned.
#:
#: Repetition count is the signal that separates the two, and it is the only one
#: that does. Measured on this machine:
#:
#:   * gzip compression ratio does not. faster-whisper already rejects segments
#:     above 2.4; the discarded text scored 1.16, and a genuine 12x loop scores
#:     only 1.78. Whisper's own mechanism is right to keep both, and deferring to
#:     it would let short loops through.
#:   * the 65% dominance ratio does not. A phrase said three times and a phrase
#:     looped twelve times both score 1.00.
#:
#: Five, and the number came from the suite rather than from my corpus. I chose
#: eight first, on a set of cases I wrote myself; the existing tests then supplied
#: two I had not thought of and that I would have broken:
#:
#:     "I'm sorry." x5   and   "Thank you." x5   must be filtered
#:
#: Five satisfies those and the reported regression together -- "Hello Grandpa."
#: said three times is three repetitions and survives. The cost is that a genuine
#: "yes yes yes yes yes yes" is discarded, which is a real false positive and the
#: right trade: a person repeating a word six times is rare, and a decoder
#: emitting a phrase five times is not.
_MIN_LOOP_REPEATS = 5

#: Chunk sizes to test for a repeating period, in words.
#:
#: Was (1, 2, 3), which structurally cannot see a loop whose period is longer --
#: "I don't know." repeated fifteen times has a four-word period, and
#: "Subtitles by the Amara.org community" a six-word one. Both are classic
#: Whisper hallucinations and both were missed at every count threshold.
_LOOP_PERIODS = (1, 2, 3, 4, 5, 6)

#: Share of chunks the repeated phrase must account for. Unchanged.
_LOOP_DOMINANCE = 0.65

#: Second, period-independent test: how varied the vocabulary is.
#:
#: The period test above chunks at a fixed stride, so it only sees a loop whose
#: period is one of ``_LOOP_PERIODS`` *and* which tiles the text evenly. A loop
#: that does neither is invisible to it, and those are not exotic:
#:
#:     7-word unit x12           84 words, 6 distinct   MISSED
#:     8-word unit x10           80 words, 3 distinct   MISSED
#:     3-word unit + stray/7     91 words, 4 distinct   MISSED
#:     3-word unit x30           90 words, 3 distinct   caught
#:
#: A live accuracy test scored one of these as 92 word errors against a
#: one-word phrase, which made the measurement meaningless.
#:
#: Unique-word ratio needs no alignment at all, and the two populations are far
#: apart for texts of this length. Measured over the corpus in
#: tests/speech/test_repetition_filter.py plus the missed shapes above and the
#: hardest real cases I could construct, counting only texts of 20+ words:
#:
#:     highest ratio among loops      0.111  ("Subtitles by the Amara.org...")
#:     lowest ratio among real speech 0.233  (a 10-word sentence said 3 times)
#:
#: so the usable band is (0.111, 0.233]. 0.16 sits at the geometric middle --
#: 1.44x above the worst loop, 1.46x below the worst real speech. 0.25 was tried
#: first and is outside the band: it discards a sentence repeated three times,
#: which the existing corpus treats as real speech.
_MIN_VARIETY_WORDS = 20
_MIN_UNIQUE_RATIO = 0.16


#: Lines Whisper writes for silence or noise, learned from video captions.
#: Matched as whole utterances (or nearly), never as words inside a request:
#: "search YouTube for subscribe button tutorials" is still heard.
_STOCK_PHRASES = (
    r"(?:you can find )?the link (?:is )?in the description(?: box)?(?: below)?",
    r"(?:please |don't forget to )?(?:like and )?subscribe(?: to (?:my|the|our) channel)?(?: for more)?",
    r"thank(?:s| you) (?:so much )?for watching(?: and see you (?:next time|in the next video))?",
    r"see you (?:in the next video|next time)",
    r"(?:subtitles|captions) by .{0,40}",
    r"thank you\.?",
    r"you",
    r"bye\.?",
    r"(?:the|i|a|so|okay)\.?",
)
_STOCK = re.compile(
    r"^\s*(?:" + "|".join(_STOCK_PHRASES) + r")[\s.!,]*$", re.IGNORECASE
)


def is_stock_whisper_phrase(text: str) -> bool:
    """The whole transcript is one of Whisper's silence phrases."""
    return bool(_STOCK.match(str(text or "")))


def _is_hallucinated_repetition(text: str) -> bool:
    """Return True if the transcribed text is a degenerate Whisper repetition loop.

    Strictly better than the rule it replaces in both directions: on the corpus
    in tests/speech/test_repetition_filter.py it keeps 15 of 15 real utterances
    (was 9) and catches 8 of 8 loops (was 5).
    """
    clean = re.sub(r"[^\w\s]", " ", text.lower()).strip()
    words = clean.split()
    if len(words) < 6:
        return False
    # Period-independent, and checked first because it catches the loops the
    # stride test structurally cannot see. Only applied to text long enough for
    # the ratio to mean something: "no no no" is three words and real.
    if len(words) >= _MIN_VARIETY_WORDS:
        if len(set(words)) / len(words) < _MIN_UNIQUE_RATIO:
            return True
    for n in _LOOP_PERIODS:
        chunks = [" ".join(words[i : i + n]) for i in range(0, len(words) - n + 1, n)]
        if len(chunks) < _MIN_LOOP_REPEATS:
            continue
        most_common = max(set(chunks), key=chunks.count)
        count = chunks.count(most_common)
        if count >= _MIN_LOOP_REPEATS and count / len(chunks) >= _LOOP_DOMINANCE:
            return True
    return False
