"""Choose the speech-to-text backend from ``[speech]`` in config.toml."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from grandpa.core.config import GrandpaConfig
    from grandpa.frontend.speech.contracts import SpeechBackend

AUTO_ORDER = ("faster-whisper",)
"""Backends ``backend = "auto"`` tries, best first."""


def build_backend(name: str, config: "GrandpaConfig") -> Optional["SpeechBackend"]:
    """The backend registered as ``name``, set up from config; ``None`` if it
    is not installed or will not start."""
    from grandpa.core.registry import SpeechRegistry

    if not SpeechRegistry.contains(name):
        return None
    try:
        backend_class = SpeechRegistry.get(name)
        if name == "faster-whisper":
            speech = config.speech
            return backend_class(
                model_size=speech.model,
                device=speech.device,
                compute_type=speech.compute_type,
            )
        return backend_class()
    except Exception:  # noqa: BLE001 - a backend that cannot start is skipped
        return None


def get_speech_backend(config: "GrandpaConfig") -> Optional["SpeechBackend"]:
    """The configured backend, or with ``auto`` the first that starts."""
    import grandpa.frontend.speech  # noqa: F401 - registers the built-in backends

    wanted = config.speech.backend
    if wanted != "auto":
        return build_backend(wanted, config)
    for name in AUTO_ORDER:
        backend = build_backend(name, config)
        if backend is not None:
            return backend
    return None


__all__ = ["AUTO_ORDER", "build_backend", "get_speech_backend"]
