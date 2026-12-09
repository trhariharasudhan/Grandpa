"""Find a working engine: the one asked for, else the configured default,
else any registered engine that answers its health check."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from grandpa.ai.engine.contract import InferenceEngine
from grandpa.core.config import GrandpaConfig
from grandpa.core.registry import EngineRegistry

logger = logging.getLogger(__name__)

Found = Tuple[str, InferenceEngine]


def _ensure_registered(name: str) -> None:
    """The two built-in engines are registered on first use, so importing
    this module does not pull in their HTTP or llama.cpp code."""
    if EngineRegistry.contains(name):
        return
    if name == "ollama":
        from grandpa.ai.runtime.ollama_adapter import OllamaBackendAdapter

        EngineRegistry.register_or_replace("ollama", OllamaBackendAdapter)
    elif name == "native":
        from grandpa.ai.runtime.native_adapter import NativeBackendAdapter

        EngineRegistry.register_or_replace("native", NativeBackendAdapter)


def _ollama_settings(config: GrandpaConfig) -> Dict[str, Any]:
    ollama = config.engine.ollama
    settings: Dict[str, Any] = {"num_ctx": ollama.num_ctx}
    host = getattr(config.engine, "ollama_host", None) or ollama.host
    if host:
        settings["host"] = host
    if getattr(ollama, "timeout", 0.0):
        settings["timeout"] = ollama.timeout
    if getattr(ollama, "keep_alive", ""):
        settings["keep_alive"] = ollama.keep_alive
    return settings


def _native_settings(config: GrandpaConfig) -> Dict[str, Any]:
    native = config.engine.native
    settings: Dict[str, Any] = {
        "n_ctx": native.n_ctx,
        "n_threads": native.n_threads,
        "n_gpu_layers": native.n_gpu_layers,
        "use_mmap": native.use_mmap,
        "use_mlock": native.use_mlock,
        "verbose": native.verbose,
    }
    if native.models_dir:
        settings["models_dir"] = native.models_dir
    return settings


def build_engine(name: str, config: GrandpaConfig) -> InferenceEngine:
    """Create the engine registered as ``name`` with its settings from config."""
    _ensure_registered(name)
    engine_class = EngineRegistry.get(name)
    if name == "ollama":
        return engine_class(**_ollama_settings(config))
    if name == "native":
        return engine_class(**_native_settings(config))
    return engine_class()


def _healthy(name: str, config: GrandpaConfig) -> Optional[InferenceEngine]:
    try:
        engine = build_engine(name, config)
        return engine if engine.health() else None
    except Exception as exc:  # noqa: BLE001 - a broken engine is just skipped
        logger.debug("Engine %r is not usable: %s", name, exc)
        return None


def discover_engines(config: GrandpaConfig) -> List[Found]:
    """Every registered engine that is up, the configured default first."""
    up = [
        (name, engine)
        for name in EngineRegistry.keys()
        if (engine := _healthy(name, config)) is not None
    ]
    default = config.engine.default
    up.sort(key=lambda item: (item[0] != default, item[0]))
    return up


def discover_models(engines: List[Found]) -> Dict[str, List[str]]:
    """Model names per engine; an engine that fails to list gets ``[]``."""
    models: Dict[str, List[str]] = {}
    for name, engine in engines:
        try:
            models[name] = engine.list_models()
        except Exception as exc:  # noqa: BLE001
            logger.debug("Engine %r could not list models: %s", name, exc)
            models[name] = []
    return models


def get_engine(
    config: GrandpaConfig, engine_key: Optional[str] = None
) -> Optional[Found]:
    """``(name, engine)`` for the engine to use, or ``None`` if nothing is up.

    Tries ``engine_key`` first, then the configured default, then whatever
    else answers.
    """
    wanted: List[str] = [k for k in (engine_key, config.engine.default) if k]
    for name in dict.fromkeys(wanted):
        if EngineRegistry.contains(name):
            engine = _healthy(name, config)
            if engine is None and name == "ollama":
                # Grandpa often starts before Ollama (at sign-in): start it
                # once rather than falling through to a cloud engine.
                from grandpa.ai.runtime.ollama_service import try_autostart_once

                if try_autostart_once():
                    engine = _healthy(name, config)
            if engine is not None:
                return name, engine
    others = discover_engines(config)
    return others[0] if others else None


__all__ = ["build_engine", "discover_engines", "discover_models", "get_engine"]
