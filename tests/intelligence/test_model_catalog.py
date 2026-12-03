"""The built-in model list, and models the engines report."""

from __future__ import annotations

from grandpa.ai.intelligence.model_catalog import (
    BUILTIN_MODELS,
    merge_discovered_models,
    register_builtin_models,
)
from grandpa.core.registry import ModelRegistry
from grandpa.core.types import ModelSpec


def test_every_built_in_model_is_registered_and_complete() -> None:
    register_builtin_models()
    for spec in BUILTIN_MODELS:
        assert ModelRegistry.contains(spec.model_id)
        assert spec.model_id and spec.name
        assert spec.context_length > 0 or spec.requires_api_key


def test_a_users_own_entry_is_never_replaced() -> None:
    first = BUILTIN_MODELS[0].model_id
    mine = ModelSpec(
        model_id=first, name="Mine", parameter_count_b=1.0, context_length=1
    )
    ModelRegistry.register_value(first, mine)
    register_builtin_models()
    merge_discovered_models("ollama", [first])
    assert ModelRegistry.get(first) is mine


def test_a_model_an_engine_reports_is_added_with_that_engine() -> None:
    merge_discovered_models("ollama", ["odin-test:latest"])
    assert "ollama" in ModelRegistry.get("odin-test:latest").supported_engines
