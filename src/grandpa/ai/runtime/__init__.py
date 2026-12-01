"""Grandpa Model Runtime subsystem — interface, adapters, and manager."""

from __future__ import annotations

from grandpa.ai.runtime.adapter import BackendAdapter
from grandpa.ai.runtime.interface import ModelRuntime, ResponseFormat, StreamChunk
from grandpa.ai.runtime.manager import get_runtime
from grandpa.ai.runtime.native_adapter import NativeBackendAdapter
from grandpa.ai.runtime.ollama_adapter import (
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
