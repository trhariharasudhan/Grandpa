"""Grandpa talking to Ollama: what it sends, what it makes of the answers,
and how each kind of failure is reported."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import MagicMock

import httpx
import pytest
import respx

from grandpa.ai.engine import (
    EngineConnectionError,
    EngineModelLoadError,
    EngineModelNotFoundError,
    EngineModelPullError,
)
from grandpa.ai.engine.ollama import OllamaEngine, normalize_ollama_host
from grandpa.core.types import Message, Role

PC = "http://pc:11434"
HI = [Message(role=Role.USER, content="Hi")]


@pytest.fixture
def ollama() -> OllamaEngine:
    return OllamaEngine(host=PC)


def _reply(text: str = "Hello!", **extra) -> httpx.Response:
    message = {"role": "assistant", "content": text, **extra}
    return httpx.Response(
        200, json={"message": message, "prompt_eval_count": 10, "eval_count": 5}
    )


def _sent(route) -> dict:
    return json.loads(route.calls.last.request.content)


def _words(ollama: OllamaEngine, body: str) -> list[str]:
    async def collect():
        return [w async for w in ollama.stream(HI, model="odin-brain:latest")]

    with respx.mock:
        respx.post(f"{PC}/api/chat").mock(return_value=httpx.Response(200, text=body))
        return asyncio.run(collect())


def _lines(*parts: dict) -> str:
    return "\n".join(json.dumps(part) for part in parts)


# --- what goes out ---------------------------------------------------------------------


def test_a_reply_and_its_token_counts(ollama) -> None:
    with respx.mock:
        route = respx.post(f"{PC}/api/chat").mock(return_value=_reply("Test reply"))
        reply = ollama.generate(HI, model="odin-brain:latest")
    assert reply["content"] == "Test reply"
    assert reply["model"] == "odin-brain:latest"
    usage = reply["usage"]
    assert usage["completion_tokens"] == 5 and usage["prompt_tokens"] >= 10
    assert usage["total_tokens"] == usage["prompt_tokens"] + 5

    sent = _sent(route)
    assert sent["think"] is False  # no hidden reasoning pass on a CPU
    assert sent["options"]["num_ctx"] == 8192
    assert sent["options"]["num_predict"] == 1024
    assert sent["options"]["repeat_penalty"] == 1.08
    assert "<|endoftext|>" in sent["options"]["stop"]
    assert "tools" not in sent
    said = route.calls.last.request.read()
    assert b"Canonical Grandpa Identity" in said  # who Grandpa is goes first


def test_the_context_size_comes_from_the_config_and_is_checked() -> None:
    small = OllamaEngine(host=PC, num_ctx=1024)
    with respx.mock:
        route = respx.post(f"{PC}/api/chat").mock(return_value=_reply())
        small.generate(HI, model="odin-mini:latest")
    assert _sent(route)["options"]["num_ctx"] == 1024
    for wrong in (0, 255, 262_145):
        with pytest.raises(ValueError, match="engine.ollama.num_ctx"):
            OllamaEngine(host=PC, num_ctx=wrong)


def test_a_huge_answer_length_is_capped(ollama) -> None:
    with respx.mock:
        route = respx.post(f"{PC}/api/chat").mock(return_value=_reply())
        ollama.generate(HI, model="odin-brain:latest", max_tokens=999_999)
    assert _sent(route)["options"]["num_predict"] == 2048


def test_tools_are_sent_only_when_given_and_calls_come_back_named(ollama) -> None:
    calls = [
        {"function": {"name": "open_app", "arguments": '{"name": "notepad"}'}},
        {"function": {"name": "get_time", "arguments": "{}"}},
    ]
    with respx.mock:
        route = respx.post(f"{PC}/api/chat").mock(
            return_value=_reply("", tool_calls=calls)
        )
        reply = ollama.generate(
            HI,
            model="odin-brain:latest",
            tools=[{"type": "function", "function": {"name": "open_app"}}],
        )
    assert "tools" in _sent(route)
    assert [c["name"] for c in reply["tool_calls"]] == ["open_app", "get_time"]
    assert reply["tool_calls"][0]["id"] == "call_0"


def test_leaked_reasoning_is_cut_from_the_reply(ollama) -> None:
    with respx.mock:
        respx.post(f"{PC}/api/chat").mock(
            return_value=_reply("I should think privately.</think>\nDone.")
        )
        assert ollama.generate(HI, model="odin-brain:latest")["content"] == "Done."


# --- failures --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "problem", [httpx.ConnectError("refused"), httpx.ReadTimeout("slow")]
)
def test_ollama_down_or_too_slow_is_a_connection_error(ollama, problem) -> None:
    with respx.mock:
        respx.post(f"{PC}/api/chat").mock(side_effect=problem)
        with pytest.raises(EngineConnectionError):
            ollama.generate(HI, model="odin-brain:latest")


def test_a_missing_model_is_named(ollama) -> None:
    with respx.mock:
        respx.post(f"{PC}/api/chat").mock(
            return_value=httpx.Response(404, text='model "odin-x" not found')
        )
        with pytest.raises(EngineModelNotFoundError) as caught:
            ollama.generate(HI, model="odin-x:latest")
    assert caught.value.model == "odin-x:latest"


def test_too_little_memory_says_so_and_suggests_the_small_model(ollama) -> None:
    error = "model requires more system memory than is available: 8.4 GiB required"
    with respx.mock:
        respx.post(f"{PC}/api/chat").mock(
            return_value=httpx.Response(500, json={"error": error})
        )
        with pytest.raises(EngineModelLoadError) as caught:
            ollama.generate(HI, model="odin-fast:latest")
    assert caught.value.low_memory is True
    assert "available memory is too low" in str(caught.value)
    assert "odin-mini:latest" in str(caught.value)


# --- models, health, host --------------------------------------------------------------


def test_installed_models_in_ollamas_order(ollama) -> None:
    listed = {"models": [{"name": "odin-brain:latest"}, {"name": "odin-mini:latest"}]}
    with respx.mock:
        respx.get(f"{PC}/api/tags").mock(return_value=httpx.Response(200, json=listed))
        assert ollama.list_models() == ["odin-brain:latest", "odin-mini:latest"]
        assert ollama.health() is True


def test_ollama_down_means_unhealthy_and_no_models(ollama) -> None:
    with respx.mock:
        respx.get(f"{PC}/api/tags").mock(side_effect=httpx.ConnectError("refused"))
        assert ollama.health() is False
        assert ollama.list_models() == []


def test_pulling_a_model(ollama) -> None:
    with respx.mock:
        route = respx.post(f"{PC}/api/pull").mock(
            return_value=httpx.Response(200, json={"status": "success"})
        )
        assert ollama.pull_model("odin-mini") == {
            "model": "odin-mini",
            "status": "success",
        }
    assert _sent(route) == {"name": "odin-mini", "stream": False}


@pytest.mark.parametrize(
    ("problem", "kind"),
    [
        (httpx.ConnectError("refused"), EngineConnectionError),
        (httpx.Response(500, text="internal error"), EngineModelPullError),
    ],
)
def test_a_failed_pull_says_why(ollama, problem, kind) -> None:
    with respx.mock:
        route = respx.post(f"{PC}/api/pull")
        if isinstance(problem, Exception):
            route.mock(side_effect=problem)
        else:
            route.mock(return_value=problem)
        with pytest.raises(kind):
            ollama.pull_model("odin-mini")


@pytest.mark.parametrize(
    ("given", "used"),
    [
        ("", "http://127.0.0.1:11434"),
        ("127.0.0.1:11434/", "http://127.0.0.1:11434"),
        ("http://localhost:11434/", "http://localhost:11434"),
    ],
)
def test_the_host_is_tidied(given, used) -> None:
    assert normalize_ollama_host(given) == used


# --- streaming -------------------------------------------------------------------------


def test_words_arrive_as_they_are_written(ollama) -> None:
    body = _lines(
        {"message": {"content": "Hello"}, "done": False},
        {"message": {"content": " world"}, "done": True},
    )
    assert "".join(_words(ollama, body)) == "Hello world"


def test_a_broken_line_is_skipped(ollama) -> None:
    body = "not json\n" + _lines({"message": {"content": "Visible"}, "done": True})
    assert _words(ollama, body) == ["Visible"]


def test_thinking_tags_never_reach_the_screen(ollama) -> None:
    body = _lines(
        {"message": {"content": "<think>private"}, "done": False},
        {"message": {"content": " thought</think>"}, "done": False},
        {"message": {"content": "Visible"}, "done": True},
    )
    assert _words(ollama, body) == ["Visible"]


def test_a_missing_model_while_streaming_is_named(ollama) -> None:
    async def run():
        async for _ in ollama.stream(HI, model="odin-x:latest"):
            pass

    with respx.mock:
        respx.post(f"{PC}/api/chat").mock(
            return_value=httpx.Response(404, text="not found")
        )
        with pytest.raises(EngineModelNotFoundError):
            asyncio.run(run())


def test_a_dropped_connection_keeps_the_words_so_far_and_closes(ollama) -> None:
    closed = []

    class Dropping:
        is_success = True

        def raise_for_status(self):
            return None

        def iter_lines(self):
            yield json.dumps({"message": {"content": "Partial"}, "done": False})
            raise httpx.ReadError("lost", request=httpx.Request("POST", PC))

    class Opened:
        def __enter__(self):
            return Dropping()

        def __exit__(self, *_):
            closed.append(True)

    ollama._client.stream = MagicMock(return_value=Opened())
    heard: list[str] = []

    async def run():
        async for word in ollama.stream(HI, model="odin-brain:latest"):
            heard.append(word)

    with pytest.raises(EngineConnectionError, match="interrupted"):
        asyncio.run(run())
    assert heard == ["Partial"] and closed == [True]
