"""The models Grandpa knows about before asking Ollama.

Two groups: Grandpa's own ODIN role models (from
:mod:`grandpa.ai.intelligence.grandpa_models`) and a short table of common
open models people pull. A model Ollama reports that is in neither gets a
plain entry from :func:`merge_discovered_models`, with family, version and
capabilities read off its tag.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from grandpa.ai.intelligence.grandpa_models import GRANDPA_MODEL_ROLES
from grandpa.core.registry import ModelRegistry
from grandpa.core.types import ModelSpec

# Tag fragment -> family name. First match wins, so "deepseek-coder" is
# "deepseek", not "code".
_FAMILIES: Tuple[str, ...] = (
    "qwen",
    "llama",
    "deepseek",
    "gemma",
    "mistral",
    "granite",
    "phi",
    "nomic",
    "llava",
    "gpt",
)

# Tag fragments -> what the model is for. First match wins.
_CAPABILITY_HINTS: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = (
    (("embed",), ("embeddings",)),
    (("eyes", "vision", "image", "llava"), ("text", "image")),
    (("coder", "code"), ("text", "code")),
)
_DEFAULT_CAPABILITIES = ("text", "chat")


def family_of(tag: str, provider: str = "") -> str:
    lowered = tag.lower()
    for family in _FAMILIES:
        if family in lowered:
            return family
    if provider:
        return provider.lower()
    return lowered.split(":")[0].split("-")[0]


def version_of(tag: str) -> str:
    """``"qwen3:8b"`` -> ``"8b"``; no tag means ``"latest"``."""
    return tag.split(":", 1)[1] if ":" in tag else "latest"


def capabilities_of(tag: str) -> Tuple[str, ...]:
    lowered = tag.lower()
    for fragments, capabilities in _CAPABILITY_HINTS:
        if any(f in lowered for f in fragments):
            return capabilities
    return _DEFAULT_CAPABILITIES


def _spec(
    tag: str,
    name: str,
    size_b: float,
    context: int,
    provider: str,
    active_b: Optional[float] = None,
    *,
    family: str = "",
    capabilities: Optional[Tuple[str, ...]] = None,
) -> ModelSpec:
    return ModelSpec(
        model_id=tag,
        name=name,
        version=version_of(tag),
        family=family or family_of(tag, provider),
        provider=provider,
        backend="ollama",
        status="available",
        capabilities=capabilities or capabilities_of(tag),
        supported_engines=("ollama",),
        parameter_count_b=size_b,
        active_parameter_count_b=active_b,
        context_length=context,
        metadata={"architecture": "moe" if active_b else "dense"},
    )


# tag, display name, size (B params), context (tokens), provider,
# active params for mixture-of-experts models.
_COMMON_MODELS: Tuple[Tuple, ...] = (
    ("qwen3:0.6b", "Qwen3 0.6B", 0.6, 40960, "alibaba"),
    ("qwen3:1.7b", "Qwen3 1.7B", 1.7, 40960, "alibaba"),
    ("qwen3:4b", "Qwen3 4B", 4.0, 262144, "alibaba"),
    ("qwen3:8b", "Qwen3 8B", 8.2, 32768, "alibaba"),
    ("qwen3:14b", "Qwen3 14B", 14.0, 40960, "alibaba"),
    ("qwen3:30b", "Qwen3 30B", 30.0, 262144, "alibaba"),
    ("qwen3:32b", "Qwen3 32B", 32.0, 32768, "alibaba"),
    ("qwen3.5:2b", "Qwen3.5 2B", 2.0, 131072, "alibaba", 0.4),
    ("qwen3.5:4b", "Qwen3.5 4B", 4.0, 131072, "alibaba", 0.8),
    ("qwen3.5:9b", "Qwen3.5 9B", 9.0, 131072, "alibaba", 1.5),
    ("qwen3.5:27b", "Qwen3.5 27B", 27.0, 131072, "alibaba", 3.0),
    ("qwen3.5:35b", "Qwen3.5 35B", 35.0, 131072, "alibaba", 3.0),
    ("gpt-oss:120b", "GPT-OSS 120B", 117.0, 131072, "open-weight", 5.1),
    ("deepseek-coder-v2:16b", "DeepSeek Coder V2 Lite", 16.0, 128000, "deepseek"),
    ("llama3.2:3b", "Llama 3.2 3B", 3.0, 131072, "meta"),
    ("mistral:7b", "Mistral 7B", 7.0, 32768, "mistral"),
    ("granite3.3:8b", "Granite 3.3 8B", 8.0, 128000, "ibm"),
)

_ODIN_MODELS: List[ModelSpec] = [
    _spec(
        role.ollama_tag,
        role.display_name,
        role.parameter_count_b,
        role.context_length,
        "grandpa-odin",
        family=role.base_family.lower().split()[0],
        capabilities=tuple(role.capabilities),
    )
    for role in GRANDPA_MODEL_ROLES
    if "embeddings" not in role.capabilities
]

BUILTIN_MODELS: List[ModelSpec] = _ODIN_MODELS + [_spec(*row) for row in _COMMON_MODELS]


def register_builtin_models() -> None:
    """Add the known models to the registry, keeping any entry already there."""
    for spec in BUILTIN_MODELS:
        if not ModelRegistry.contains(spec.model_id):
            ModelRegistry.register_value(spec.model_id, spec)


def merge_discovered_models(engine_key: str, model_ids: List[str]) -> None:
    """Add a plain entry for each model an engine reported that is not known."""
    for tag in model_ids:
        if ModelRegistry.contains(tag):
            continue
        ModelRegistry.register_value(
            tag,
            ModelSpec(
                model_id=tag,
                name=tag,
                version=version_of(tag),
                family=family_of(tag),
                backend=engine_key,
                status="available",
                capabilities=capabilities_of(tag),
                supported_engines=(engine_key,),
            ),
        )


__all__ = [
    "BUILTIN_MODELS",
    "capabilities_of",
    "family_of",
    "merge_discovered_models",
    "register_builtin_models",
    "version_of",
]
