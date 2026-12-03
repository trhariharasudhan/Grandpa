"""Finding an engine that answers, and the reply contract every engine keeps."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import pytest

from grandpa.ai.engine import finder
from grandpa.ai.engine.contract import InferenceEngine, StreamChunk
from grandpa.core.config import GrandpaConfig
from grandpa.core.registry import EngineRegistry
from grandpa.core.types import Message, Role


class Pretend(InferenceEngine):
    """An engine that is up or down, with a fixed model list and reply."""

    engine_id = "pretend"

    def __init__(self, up: bool = True, models=(), words=()) -> None:
        self.up, self.models, self.words = up, list(models), list(words)

    def generate(self, messages, *, model, **kwargs):
        return {"content": "".join(self.words), "usage": {}}

    async def stream(self, messages, *, model, **kwargs) -> AsyncIterator[str]:
        for word in self.words:
            yield word

    def list_models(self):
        if self.models == ["boom"]:
            raise RuntimeError("listing failed")
        return self.models

    def health(self) -> bool:
        return self.up


@pytest.fixture
def machines(monkeypatch):
    """Register engine names and decide which of them are up."""
    up: dict[str, bool] = {}

    def add(**state: bool) -> GrandpaConfig:
        for name, running in state.items():
            EngineRegistry.register_or_replace(name, Pretend)
            up[name] = running
        return GrandpaConfig()

    monkeypatch.setattr(finder, "build_engine", lambda name, config: Pretend(up[name]))
    return add


def test_only_engines_that_answer_are_found_default_first(machines) -> None:
    config = machines(alpha=True, beta=True, gamma=False)
    config.engine.default = "beta"
    assert [name for name, _ in finder.discover_engines(config)] == ["beta", "alpha"]


def test_a_requested_engine_that_is_down_falls_back_to_one_that_is_up(machines) -> None:
    config = machines(requested=False, running=True)
    config.engine.default = "requested"
    found = finder.get_engine(config, engine_key="requested")
    assert found is not None and found[0] == "running"


def test_nothing_up_means_none(machines) -> None:
    assert finder.get_engine(machines(only=False)) is None


def test_models_are_listed_per_engine_and_a_failure_is_an_empty_list() -> None:
    found = finder.discover_models(
        [
            ("ollama", Pretend(models=["odin-brain"])),
            ("other", Pretend(models=["boom"])),
        ]
    )
    assert found == {"ollama": ["odin-brain"], "other": []}


def test_a_stream_chunk_starts_empty() -> None:
    assert StreamChunk() == StreamChunk(None, None, None, None)


@pytest.mark.parametrize("words", [["Hello", " world"], []])
def test_stream_full_wraps_the_words_and_always_ends_with_stop(words) -> None:
    async def collect():
        hello = [Message(role=Role.USER, content="hi")]
        return [c async for c in Pretend(words=words).stream_full(hello, model="m")]

    pieces = asyncio.run(collect())
    assert [p.content for p in pieces[:-1]] == words
    assert pieces[-1].finish_reason == "stop"
