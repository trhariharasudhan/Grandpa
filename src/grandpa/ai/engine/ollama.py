"""Ollama as an engine: the HTTP work is done by the runtime adapter."""

from __future__ import annotations

from grandpa.ai.engine.contract import InferenceEngine
from grandpa.ai.runtime.ollama_adapter import (
    OllamaBackendAdapter,
    normalize_ollama_host,
)
from grandpa.core.registry import EngineRegistry


@EngineRegistry.register("ollama")
class OllamaEngine(OllamaBackendAdapter, InferenceEngine):
    """Local models served by Ollama (``http://localhost:11434`` by default)."""

    engine_id = "ollama"


__all__ = ["OllamaEngine", "normalize_ollama_host"]
