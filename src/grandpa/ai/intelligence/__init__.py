"""Which models Grandpa knows, and what each ODIN role model is for."""

from __future__ import annotations

from grandpa.ai.intelligence.model_catalog import (
    BUILTIN_MODELS,
    merge_discovered_models,
    register_builtin_models,
)

__all__ = ["BUILTIN_MODELS", "merge_discovered_models", "register_builtin_models"]
