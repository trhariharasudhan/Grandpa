"""Engines: the runtimes Grandpa talks to models through.

``get_engine(config)`` returns the engine to use. Errors an engine can raise
are re-exported here under ``Engine*`` names.
"""

from __future__ import annotations

import grandpa.ai.engine.ollama  # noqa: F401  (registers "ollama")
from grandpa.ai.engine.contract import InferenceEngine
from grandpa.ai.engine.finder import discover_engines, discover_models, get_engine
from grandpa.ai.runtime.exceptions import (
    RuntimeConnectionError as EngineConnectionError,
)
from grandpa.ai.runtime.exceptions import (
    RuntimeModelLoadError as EngineModelLoadError,
)
from grandpa.ai.runtime.exceptions import (
    RuntimeModelNotFoundError as EngineModelNotFoundError,
)
from grandpa.ai.runtime.exceptions import (
    RuntimeModelPullError as EngineModelPullError,
)
from grandpa.ai.runtime.utils import estimate_prompt_tokens, messages_to_dicts

__all__ = [
    "EngineConnectionError",
    "EngineModelLoadError",
    "EngineModelNotFoundError",
    "EngineModelPullError",
    "InferenceEngine",
    "discover_engines",
    "discover_models",
    "estimate_prompt_tokens",
    "get_engine",
    "messages_to_dicts",
]
