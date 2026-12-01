"""What every engine (Ollama, native GGUF, cloud, the remote PC) must offer.

The full method list lives in :class:`grandpa.ai.runtime.interface.ModelRuntime`:
``generate``, ``stream``, ``stream_full``, ``list_models``, ``health``,
``close`` and ``prepare``. An engine adds two facts about itself: its short
``engine_id`` (the name used in ``config.toml`` and ``grandpa model``) and
whether it sends text off the machine (``is_cloud``).
"""

from __future__ import annotations

from abc import ABC

from grandpa.ai.runtime.interface import ModelRuntime, ResponseFormat, StreamChunk


class InferenceEngine(ModelRuntime, ABC):
    """An engine Grandpa can chat through.

    Register a class with ``@EngineRegistry.register("name")`` so
    :func:`grandpa.ai.engine.get_engine` can find it by name.
    """

    engine_id: str = ""
    is_cloud: bool = False


__all__ = ["InferenceEngine", "ResponseFormat", "StreamChunk"]
