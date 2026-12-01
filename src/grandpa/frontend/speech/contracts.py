"""What a speech backend must offer, for both directions.

Speech to text: :class:`SpeechBackend` turns audio bytes into a
:class:`TranscriptionResult` (with optional timed :class:`Segment` pieces).
Text to speech: :class:`TTSBackend` turns text into a :class:`TTSResult`.
Backends register themselves in ``SpeechRegistry`` / ``TTSRegistry`` under a
short name and are picked by ``[speech] backend`` / ``[tts] backend``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

# --- hearing ------------------------------------------------------------------


@dataclass
class Segment:
    """Part of a transcript, with its start and end in seconds."""

    text: str
    start: float
    end: float
    confidence: Optional[float] = None


@dataclass
class TranscriptionResult:
    """What was heard."""

    text: str
    language: Optional[str] = None
    confidence: Optional[float] = None
    duration_seconds: float = 0.0
    segments: List[Segment] = field(default_factory=list)


class SpeechBackend(ABC):
    """Speech to text."""

    backend_id: str = ""

    @abstractmethod
    def transcribe(
        self, audio: bytes, *, format: str = "wav", language: Optional[str] = None
    ) -> TranscriptionResult:
        """Text of ``audio``; ``language`` empty means detect it."""

    @abstractmethod
    def health(self) -> bool:
        """True when the backend can transcribe now."""

    @abstractmethod
    def supported_formats(self) -> List[str]:
        """Audio formats ``transcribe`` accepts, e.g. ``["wav"]``."""


# --- speaking -----------------------------------------------------------------


@dataclass
class TTSResult:
    """Spoken audio and what produced it."""

    audio: bytes
    format: str = "mp3"
    duration_seconds: float = 0.0
    voice_id: str = ""
    sample_rate: int = 24000
    metadata: Dict[str, Any] = field(default_factory=dict)

    def save(self, path: Path) -> Path:
        path.write_bytes(self.audio)
        return path


class TTSBackend(ABC):
    """Text to speech."""

    backend_id: str = ""

    @abstractmethod
    def synthesize(
        self,
        text: str,
        *,
        voice_id: str = "",
        speed: float = 1.0,
        output_format: str = "mp3",
    ) -> TTSResult:
        """Audio for ``text``."""

    @abstractmethod
    def available_voices(self) -> List[str]:
        """Voice ids ``synthesize`` accepts."""

    @abstractmethod
    def health(self) -> bool:
        """True when the backend can speak now."""


__all__ = [
    "Segment",
    "SpeechBackend",
    "TTSBackend",
    "TTSResult",
    "TranscriptionResult",
]
