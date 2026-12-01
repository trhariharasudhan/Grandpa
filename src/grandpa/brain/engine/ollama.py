"""Ollama inference engine backend."""

from __future__ import annotations

from grandpa.brain.engine._stubs import InferenceEngine
from grandpa.brain.runtime.ollama_adapter import (
    OllamaBackendAdapter,
    normalize_ollama_host,
)
from grandpa.platform.core.registry import EngineRegistry


@EngineRegistry.register("ollama")
class OllamaEngine(OllamaBackendAdapter, InferenceEngine):
    """Ollama inference engine backed by OllamaBackendAdapter."""

    engine_id = "ollama"


__all__ = [
    "OllamaEngine",
    "normalize_ollama_host",
]
