"""What users see the engine called: the Odin Engine.

Grandpa's engine layer (this package: finding a runtime, routing, retries,
tools) is the Odin Engine. Underneath, today, it runs local models through
Ollama (or llama.cpp in-process, or a cloud fallback); those runtime names
are internal and stay out of the user's view, like the base models behind
Grandpa's own odin-* models.
"""

from __future__ import annotations

ENGINE_NAME = "Odin Engine"
_LOCAL = {"ollama", "native", "llamacpp", "llama-cpp", "llama_cpp", ""}


def engine_label(runtime: str | None) -> str:
    """'Odin Engine', or 'Odin Engine (cloud)' when a cloud runtime answers."""
    key = (runtime or "").strip().lower()
    return ENGINE_NAME if key in _LOCAL else f"{ENGINE_NAME} (cloud)"


__all__ = ["ENGINE_NAME", "engine_label"]
