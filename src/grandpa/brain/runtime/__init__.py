"""Grandpa Model Runtime subsystem — interface, adapters, and manager."""

from __future__ import annotations

from grandpa.brain.runtime.adapter import BackendAdapter
from grandpa.brain.runtime.interface import ModelRuntime, ResponseFormat, StreamChunk
from grandpa.brain.runtime.manager import get_runtime
from grandpa.brain.runtime.native_adapter import NativeBackendAdapter
from grandpa.brain.runtime.ollama_adapter import (
    OllamaBackendAdapter,
    normalize_ollama_host,
)

__all__ = [
    "BackendAdapter",
    "ModelRuntime",
    "NativeBackendAdapter",
    "OllamaBackendAdapter",
    "ResponseFormat",
    "StreamChunk",
    "get_runtime",
    "normalize_ollama_host",
]
