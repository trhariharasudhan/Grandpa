"""Ollama backend adapter conforming to Grandpa ModelRuntime interface."""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import AsyncIterator, Sequence
from typing import Any, Dict, List

import httpx

from grandpa.brain.prompt.identity import ensure_grandpa_identity
from grandpa.brain.response_cleanup import clean_assistant_response
from grandpa.brain.runtime.adapter import BackendAdapter
from grandpa.brain.runtime.exceptions import (
    RuntimeConnectionError,
    RuntimeModelLoadError,
    RuntimeModelNotFoundError,
    RuntimeModelPullError,
)
from grandpa.brain.runtime.interface import StreamChunk
from grandpa.brain.runtime.utils import (
    estimate_prompt_tokens,
    local_port_is_open,
    messages_to_dicts,
)
from grandpa.platform.core.config import validate_ollama_num_ctx
from grandpa.platform.core.types import Message

logger = logging.getLogger(__name__)

_MAX_NUM_PREDICT = 2048
_DEFAULT_STOP_SEQUENCES = ["<|im_end|>", "<|endoftext|>"]
_DEFAULT_OLLAMA_HOST = "http://127.0.0.1:11434"

DEFAULT_OLLAMA_TIMEOUT = 900.0
"""Seconds to wait for one Ollama response.

Measured, not guessed, and revised once by measurement. The old fixed 180s was
far below the cost of a *cold* first request. On the development machine, with
the action catalogue's 60 tool definitions in the prompt (21 KB):

===============  ==========  =========
model            cold        warm
===============  ==========  =========
grandpa-brain    439s, 602s  7.4s
grandpa-mini     63s         0.8s
===============  ==========  =========

Only 15s of the 439 was model loading; the rest was prompt evaluation. Two cold
measurements of the same path came out 439s and over 600s, so a 600s default was
still losing a first request to the clock. 900s covers both with margin.

A long read timeout does not make a dead server slow to detect: the connect
timeout stays at :data:`_CONNECT_TIMEOUT`, so an unreachable Ollama still fails
in seconds. The cost of a high read timeout is bounded to a model that is
genuinely still working. Override with ``engine.ollama.timeout`` in config, or
the ``GRANDPA_OLLAMA_TIMEOUT`` environment variable for one run.
"""

_CONNECT_TIMEOUT = 10.0
"""Establishing the TCP connection is fast or not happening at all."""

DEFAULT_KEEP_ALIVE = "30m"
"""How long Ollama should hold the model in memory after a request.

Ollama's own default is 5 minutes, and the adapter never set this, so a user
who asked something, thought for six minutes and asked again paid the entire
cold-start cost twice.

That cost is not the model loading. Measured on the development machine with
the action catalogue in the prompt:

=========================================  =======  ======  ============
request                                    wall     load    prompt eval
=========================================  =======  ======  ============
cold, no tools                              27.7s   19.5s    4.8s /   47 tok
cold, 10 tools                              83.9s   21.7s   58.5s /  727 tok
cold, 86 tools                             559.9s   17.8s  532.7s / 5306 tok
warm, 86 tools                               8.2s    0.0s    0.8s / 5306 tok
after 6m idle, keep_alive=30m                9.8s    0.0s    1.5s / 5306 tok
=========================================  =======  ======  ============

Loading the weights is ~20s regardless. The other ~530s is *evaluating the tool
definitions*, at roughly ten tokens a second on this hardware -- and Ollama
caches that evaluation alongside the loaded model, which is why the warm
request costs 0.8s for the same 5306 tokens.

**Do not read 5306/0.8 as an evaluation rate.** Those last two rows re-sent a
*byte-identical* prompt, so 0.8s is the price of a cache hit, not of evaluating
5306 tokens. Measured separately on the same machine, true warm evaluation of
an uncached prompt runs at roughly 50-230 tokens a second depending on load --
two orders of magnitude slower than 5306/0.8 suggests. Reading that figure as a
rate makes prompt evaluation look free once the model is warm, and it is not:
on the voice path it is the larger half of a warm turn. See
:func:`grandpa.brain.core_ai_brain.build_brain_context` for what the cache will and
will not do for a conversation.

So keep_alive is the fix for the repeated cost: the last row is the same
request after longer than Ollama's own default would have kept it, and it is
50x cheaper than the cold one. The first request of all still pays, which is
what :func:`grandpa.interface.cli._tool_loop.warn_if_cold` is for.

Override with ``engine.ollama.keep_alive`` in config, or
``GRANDPA_OLLAMA_KEEP_ALIVE`` for one run. "0" tells Ollama to unload
immediately, which is the old behaviour and costs the full price every time.
"""


def resolve_keep_alive(keep_alive: str | None = None) -> str:
    """``GRANDPA_OLLAMA_KEEP_ALIVE``, else the caller's value, else the default."""
    raw = os.environ.get("GRANDPA_OLLAMA_KEEP_ALIVE", "").strip()
    if raw:
        return raw
    if keep_alive:
        return str(keep_alive)
    return DEFAULT_KEEP_ALIVE


def resolve_ollama_timeout(timeout: float | None = None) -> float:
    """``GRANDPA_OLLAMA_TIMEOUT``, else the caller's value, else the default."""
    raw = os.environ.get("GRANDPA_OLLAMA_TIMEOUT", "").strip()
    if raw:
        try:
            parsed = float(raw)
        except ValueError:
            logger.warning(
                "GRANDPA_OLLAMA_TIMEOUT=%r is not a number; using %.0fs",
                raw,
                timeout if timeout else DEFAULT_OLLAMA_TIMEOUT,
            )
        else:
            if parsed > 0:
                return parsed
            logger.warning("GRANDPA_OLLAMA_TIMEOUT must be positive; ignoring %r", raw)
    if timeout and timeout > 0:
        return float(timeout)
    return DEFAULT_OLLAMA_TIMEOUT


_LOW_MEMORY_MARKERS = (
    "not enough memory",
    "out of memory",
    "insufficient memory",
    "memory required",
    "system memory",
    "available memory",
    "failed to allocate",
    "cuda out of memory",
)


def normalize_ollama_host(host: str | None) -> str:
    """Return a usable Ollama HTTP base URL."""
    value = (host or "").strip() or _DEFAULT_OLLAMA_HOST
    if "://" not in value:
        value = f"http://{value}"
    return value.rstrip("/")


def _generation_options(
    temperature: float,
    max_tokens: int,
    kwargs: dict[str, Any],
) -> Dict[str, Any]:
    requested = _coerce_positive_int(max_tokens, default=1024)
    options: Dict[str, Any] = {
        "temperature": temperature,
        "num_predict": min(requested, _MAX_NUM_PREDICT),
        "num_ctx": kwargs.get("num_ctx", 8192),
        "repeat_penalty": kwargs.get("repeat_penalty", 1.08),
    }
    # Only send top_p when a caller sets it, so Ollama keeps its own default.
    top_p = kwargs.get("top_p")
    if top_p is not None:
        options["top_p"] = top_p
    stop = kwargs.get("stop", _DEFAULT_STOP_SEQUENCES)
    if isinstance(stop, str):
        stop = [stop]
    if stop:
        options["stop"] = list(stop)
    return options


def _coerce_positive_int(value: Any, *, default: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _visible_stream_delta(content: str, state: dict[str, bool]) -> str:
    """Drop explicit streamed reasoning tags without delaying normal tokens."""
    if not content:
        return ""
    text = str(content)
    lower = text.lower()
    if state.get("in_reasoning"):
        end = _first_reasoning_end(lower)
        if end is None:
            return ""
        text = text[end:]
        lower = text.lower()
        state["in_reasoning"] = False

    visible = ""
    while text:
        lower = text.lower()
        start = _first_reasoning_start(lower)
        if start is None:
            visible += text
            break
        visible += text[: start[0]]
        text = text[start[1] :]
        lower = text.lower()
        end = _first_reasoning_end(lower)
        if end is None:
            state["in_reasoning"] = True
            break
        text = text[end:]
    return visible


def _first_reasoning_start(lower_text: str) -> tuple[int, int] | None:
    starts = [
        (lower_text.find(tag), len(tag))
        for tag in ("<think>", "<thinking>", "<analysis>", "<reasoning>")
        if lower_text.find(tag) >= 0
    ]
    if not starts:
        return None
    index, length = min(starts)
    return index, index + length


def _first_reasoning_end(lower_text: str) -> int | None:
    ends = [
        (lower_text.find(tag), len(tag))
        for tag in ("</think>", "</thinking>", "</analysis>", "</reasoning>")
        if lower_text.find(tag) >= 0
    ]
    if not ends:
        return None
    index, length = min(ends)
    return index + length


class OllamaBackendAdapter(BackendAdapter):
    """Adapter bridging Ollama REST API to Grandpa ModelRuntime interface."""

    adapter_name = "ollama"
    supports_streaming = True

    _DEFAULT_HOST = _DEFAULT_OLLAMA_HOST

    def __init__(
        self,
        host: str | None = None,
        *,
        timeout: float | None = None,
        num_ctx: int = 8192,
        keep_alive: str | None = None,
    ) -> None:
        if host is None:
            env_host = os.environ.get("OLLAMA_HOST")
            host = env_host or self._DEFAULT_HOST
        self._host = normalize_ollama_host(host)
        self._timeout = resolve_ollama_timeout(timeout)
        self._keep_alive = resolve_keep_alive(keep_alive)
        self._client = httpx.Client(
            base_url=self._host,
            timeout=httpx.Timeout(self._timeout, connect=_CONNECT_TIMEOUT),
        )
        self._num_ctx = validate_ollama_num_ctx(num_ctx)
        self._last_stream_usage: Dict[str, int] = {}

    def _transport_error(
        self,
        exc: Exception,
        *,
        model: str = "",
        started: float | None = None,
    ) -> RuntimeConnectionError:
        """Say which model we were waiting on, and for how long.

        "Ollama not reachable" was the same sentence whether the server was
        down or a large model was still evaluating a long prompt, which made a
        slow first request look like a broken install.
        """
        waited = f" after {time.monotonic() - started:.0f}s" if started else ""
        subject = f"{model!r}" if model else "Ollama"
        if isinstance(exc, httpx.TimeoutException):
            return RuntimeConnectionError(
                f"{subject} did not answer within the {self._timeout:.0f}s "
                f"timeout{waited} at {self._host}. A large model's first request "
                "can take minutes, especially with many tool definitions in the "
                "prompt; raise engine.ollama.timeout in config or set "
                "GRANDPA_OLLAMA_TIMEOUT for one run."
            )
        return RuntimeConnectionError(f"Ollama not reachable at {self._host}{waited}")

    def generate(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        if model.startswith("@"):  # a cloud provider (grandpa.brain.engine.cloud)
            from grandpa.brain.engine.cloud import client_for

            client, name = client_for(model)
            return client.generate(
                messages,
                model=name,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
        messages = ensure_grandpa_identity(messages, model)
        msg_dicts = messages_to_dicts(messages)
        for md in msg_dicts:
            for tc in md.get("tool_calls", []):
                fn = tc.get("function", {})
                args = fn.get("arguments")
                if isinstance(args, str):
                    try:
                        fn["arguments"] = json.loads(args)
                    except (json.JSONDecodeError, TypeError):
                        pass
        payload: Dict[str, Any] = {
            "model": model,
            "messages": msg_dicts,
            "stream": False,
            "options": _generation_options(
                temperature,
                max_tokens,
                {"num_ctx": self._num_ctx, **kwargs},
            ),
        }
        payload["keep_alive"] = self._keep_alive
        if "think" not in kwargs:
            payload["think"] = False
        elif kwargs["think"] is not None:
            payload["think"] = kwargs["think"]

        tools = kwargs.get("tools")
        if tools:
            payload["tools"] = tools

        response_format = kwargs.get("response_format")
        if response_format is not None:
            from grandpa.brain.runtime.interface import ResponseFormat

            if isinstance(response_format, ResponseFormat):
                payload["format"] = "json"
            elif isinstance(response_format, dict):
                payload["format"] = "json"
        started = time.monotonic()
        try:
            resp = self._client.post("/api/chat", json=payload)
            if resp.status_code == 400 and tools:
                payload.pop("tools", None)
                resp = self._client.post("/api/chat", json=payload)
            resp.raise_for_status()
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise self._transport_error(exc, model=model, started=started) from exc
        except httpx.HTTPStatusError as exc:
            body = exc.response.text[:500] if exc.response else ""
            if _is_model_not_found_error(exc.response.status_code, body):
                raise RuntimeModelNotFoundError(
                    model,
                    f"Ollama model {model!r} is not installed.",
                ) from exc
            if _is_model_load_error(body):
                raise RuntimeModelLoadError(
                    model,
                    _format_model_load_error(model, body),
                    low_memory=_is_low_memory_error(body),
                ) from exc
            raise RuntimeError(
                f"Ollama returned {exc.response.status_code}: {_extract_ollama_error(body)}"
            ) from exc

        data = resp.json()
        reported_prompt = data.get("prompt_eval_count", 0)
        estimated_prompt = estimate_prompt_tokens(messages)
        prompt_tokens = max(reported_prompt, estimated_prompt)
        prompt_tokens_evaluated = (
            reported_prompt if reported_prompt > 0 else prompt_tokens
        )
        completion_tokens = data.get("eval_count", 0)
        content = clean_assistant_response(
            data.get("message", {}).get("content", ""),
            fallback="",
        )
        result: Dict[str, Any] = {
            "content": content,
            "usage": {
                "prompt_tokens": prompt_tokens,
                "prompt_tokens_evaluated": prompt_tokens_evaluated,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
            "model": data.get("model", model),
            "finish_reason": "stop",
        }
        result["ttft"] = data.get("prompt_eval_duration", 0) / 1e9
        result["engine_timing"] = {
            k: data[k]
            for k in (
                "total_duration",
                "load_duration",
                "prompt_eval_duration",
                "eval_duration",
            )
            if k in data
        }
        raw_tool_calls = data.get("message", {}).get("tool_calls", [])
        if raw_tool_calls:
            tool_calls = []
            for i, tc in enumerate(raw_tool_calls):
                raw_args = tc.get("function", {}).get(
                    "arguments",
                    "{}",
                )
                tool_calls.append(
                    {
                        "id": tc.get("id", f"call_{i}"),
                        "name": tc.get("function", {}).get("name", ""),
                        "arguments": (
                            json.dumps(raw_args)
                            if isinstance(raw_args, dict)
                            else raw_args
                        ),
                    }
                )
            result["tool_calls"] = tool_calls
        return result

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        if model.startswith("@"):  # a cloud provider (grandpa.brain.engine.cloud)
            from grandpa.brain.engine.cloud import client_for

            client, name = client_for(model)
            async for piece in client.stream(
                messages,
                model=name,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            ):
                yield piece
            return
        messages = ensure_grandpa_identity(messages, model)
        payload: Dict[str, Any] = {
            "model": model,
            "messages": messages_to_dicts(messages),
            "stream": True,
            "options": _generation_options(
                temperature,
                max_tokens,
                {"num_ctx": self._num_ctx, **kwargs},
            ),
        }
        payload["keep_alive"] = self._keep_alive
        if "think" not in kwargs:
            payload["think"] = False
        elif kwargs["think"] is not None:
            payload["think"] = kwargs["think"]
        try:
            with self._client.stream("POST", "/api/chat", json=payload) as resp:
                if not resp.is_success:
                    resp.read()
                resp.raise_for_status()
                stream_state = {"in_reasoning": False}
                for line in resp.iter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        logger.warning("Ignoring malformed Ollama stream chunk")
                        continue
                    content = _visible_stream_delta(
                        chunk.get("message", {}).get("content", ""),
                        stream_state,
                    )
                    if content:
                        yield content
                    if chunk.get("done", False):
                        reported_prompt = chunk.get("prompt_eval_count", 0)
                        est_prompt = estimate_prompt_tokens(messages)
                        full_prompt = max(reported_prompt, est_prompt)
                        evaluated = (
                            reported_prompt if reported_prompt > 0 else full_prompt
                        )
                        comp = chunk.get("eval_count", 0)
                        self._last_stream_usage = {
                            "prompt_tokens": full_prompt,
                            "prompt_tokens_evaluated": evaluated,
                            "completion_tokens": comp,
                            "total_tokens": full_prompt + comp,
                        }
                        break
        except httpx.RequestError as exc:
            raise RuntimeConnectionError(
                f"Ollama stream was interrupted at {self._host}"
            ) from exc
        except httpx.HTTPStatusError as exc:
            body = exc.response.text[:500] if exc.response else ""
            if _is_model_not_found_error(exc.response.status_code, body):
                raise RuntimeModelNotFoundError(
                    model,
                    f"Ollama model {model!r} is not installed.",
                ) from exc
            if _is_model_load_error(body):
                raise RuntimeModelLoadError(
                    model,
                    _format_model_load_error(model, body),
                    low_memory=_is_low_memory_error(body),
                ) from exc
            raise RuntimeError(
                f"Ollama returned {exc.response.status_code}: "
                f"{_extract_ollama_error(body)}"
            ) from exc

    def generate_streaming(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        on_text: Any,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """:meth:`generate`, but the reply's text is passed to ``on_text`` as
        it arrives. Returns the same dict as :meth:`generate`.

        Same options as :meth:`generate` (``num_ctx``, ``keep_alive``): a
        different context size would make Ollama reload the model. Anything
        that goes wrong before the first word falls back to :meth:`generate`,
        so streaming can only ever make a reply appear sooner.
        """
        if model.startswith("@"):  # a cloud provider (grandpa.brain.engine.cloud)
            from grandpa.brain.engine.cloud import client_for

            client, name = client_for(model)
            return client.generate_streaming(
                messages,
                model=name,
                on_text=on_text,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
        messages = ensure_grandpa_identity(messages, model)
        msg_dicts = messages_to_dicts(messages)
        for md in msg_dicts:
            for tc in md.get("tool_calls", []):
                fn = tc.get("function", {})
                args = fn.get("arguments")
                if isinstance(args, str):
                    try:
                        fn["arguments"] = json.loads(args)
                    except (json.JSONDecodeError, TypeError):
                        pass
        payload: Dict[str, Any] = {
            "model": model,
            "messages": msg_dicts,
            "stream": True,
            "options": _generation_options(
                temperature,
                max_tokens,
                {"num_ctx": self._num_ctx, **kwargs},
            ),
            "keep_alive": self._keep_alive,
        }
        if "think" not in kwargs:
            payload["think"] = False
        elif kwargs["think"] is not None:
            payload["think"] = kwargs["think"]
        tools = kwargs.get("tools")
        if tools:
            payload["tools"] = tools

        text_parts: List[str] = []
        raw_calls: List[Dict[str, Any]] = []
        data_done: Dict[str, Any] = {}
        state = {"in_reasoning": False}
        started_output = False
        try:
            with self._client.stream("POST", "/api/chat", json=payload) as resp:
                if resp.status_code >= 400:
                    resp.read()
                    raise httpx.HTTPStatusError(
                        "stream refused", request=resp.request, response=resp
                    )
                for line in resp.iter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    message = chunk.get("message", {}) or {}
                    delta = _visible_stream_delta(message.get("content", ""), state)
                    if delta:
                        text_parts.append(delta)
                        started_output = True
                        try:
                            on_text(delta)
                        except Exception:  # noqa: BLE001 - a display never stops a reply
                            logger.debug("stream sink failed", exc_info=True)
                    raw_calls.extend(message.get("tool_calls") or [])
                    if chunk.get("done", False):
                        data_done = chunk
                        break
        except Exception:
            if started_output:
                raise
            # Nothing shown yet: the plain request gives the same answer
            # (and the same, well-tested error messages).
            return self.generate(
                messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )

        reported_prompt = data_done.get("prompt_eval_count", 0)
        prompt_tokens = max(reported_prompt, estimate_prompt_tokens(messages))
        completion_tokens = data_done.get("eval_count", 0)
        result: Dict[str, Any] = {
            "content": clean_assistant_response("".join(text_parts), fallback=""),
            "usage": {
                "prompt_tokens": prompt_tokens,
                "prompt_tokens_evaluated": reported_prompt or prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
            "model": data_done.get("model", model),
            "finish_reason": "stop",
            "ttft": data_done.get("prompt_eval_duration", 0) / 1e9,
        }
        if raw_calls:
            result["tool_calls"] = [
                {
                    "id": tc.get("id", f"call_{i}"),
                    "name": (tc.get("function", {}) or {}).get("name", ""),
                    "arguments": (
                        json.dumps(raw_args)
                        if isinstance(
                            raw_args := (tc.get("function", {}) or {}).get(
                                "arguments", "{}"
                            ),
                            dict,
                        )
                        else raw_args
                    ),
                }
                for i, tc in enumerate(raw_calls)
            ]
        return result

    async def stream_full(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[StreamChunk]:
        messages = ensure_grandpa_identity(messages, model)
        msg_dicts = messages_to_dicts(messages)
        for md in msg_dicts:
            for tc in md.get("tool_calls", []):
                fn = tc.get("function", {})
                args = fn.get("arguments")
                if isinstance(args, str):
                    try:
                        fn["arguments"] = json.loads(args)
                    except (json.JSONDecodeError, TypeError):
                        pass

        payload: Dict[str, Any] = {
            "model": model,
            "messages": msg_dicts,
            "stream": True,
            "options": _generation_options(temperature, max_tokens, kwargs),
        }
        if "think" not in kwargs:
            payload["think"] = False
        elif kwargs["think"] is not None:
            payload["think"] = kwargs["think"]

        tools = kwargs.get("tools")
        if tools:
            payload["tools"] = tools

        async for chunk in self._run_stream(
            payload, messages, retry_without_tools=bool(tools)
        ):
            yield chunk

    async def _run_stream(
        self,
        payload: Dict[str, Any],
        messages: Sequence[Message],
        *,
        retry_without_tools: bool,
    ) -> AsyncIterator[StreamChunk]:
        try:
            with self._client.stream("POST", "/api/chat", json=payload) as resp:
                if resp.status_code == 400 and retry_without_tools:
                    payload.pop("tools", None)
                    async for c in self._run_stream(
                        payload, messages, retry_without_tools=False
                    ):
                        yield c
                    return
                resp.raise_for_status()

                finish_reason: str | None = None
                stream_state = {"in_reasoning": False}
                for line in resp.iter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    message = chunk.get("message", {}) or {}
                    content = _visible_stream_delta(
                        message.get("content", ""),
                        stream_state,
                    )
                    raw_tool_calls = message.get("tool_calls") or []

                    if content:
                        yield StreamChunk(content=content)

                    if raw_tool_calls:
                        fragments: List[Dict[str, Any]] = []
                        for i, tc in enumerate(raw_tool_calls):
                            fn = tc.get("function", {}) or {}
                            raw_args = fn.get("arguments", "{}")
                            args_str = (
                                json.dumps(raw_args)
                                if isinstance(raw_args, dict)
                                else str(raw_args)
                            )
                            fragments.append(
                                {
                                    "index": i,
                                    "id": tc.get("id", f"call_{i}"),
                                    "type": "function",
                                    "function": {
                                        "name": fn.get("name", ""),
                                        "arguments": args_str,
                                    },
                                }
                            )
                        yield StreamChunk(tool_calls=fragments)
                        finish_reason = "tool_calls"

                    if chunk.get("done", False):
                        reported_prompt = chunk.get("prompt_eval_count", 0)
                        est_prompt = estimate_prompt_tokens(messages)
                        full_prompt = max(reported_prompt, est_prompt)
                        evaluated = (
                            reported_prompt if reported_prompt > 0 else full_prompt
                        )
                        comp = chunk.get("eval_count", 0)
                        self._last_stream_usage = {
                            "prompt_tokens": full_prompt,
                            "prompt_tokens_evaluated": evaluated,
                            "completion_tokens": comp,
                            "total_tokens": full_prompt + comp,
                        }
                        if finish_reason is None:
                            finish_reason = chunk.get("done_reason") or "stop"
                        yield StreamChunk(
                            finish_reason=finish_reason,
                            usage=dict(self._last_stream_usage),
                        )
                        break
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise self._transport_error(
                exc, model=str(payload.get("model", ""))
            ) from exc

    def list_models(self) -> List[str]:
        try:
            resp = self._client.get("/api/tags")
            resp.raise_for_status()
        except (
            httpx.ConnectError,
            httpx.TimeoutException,
            httpx.HTTPStatusError,
        ) as exc:
            logger.warning(
                "Failed to list models from Ollama at %s: %s",
                self._host,
                exc,
            )
            return self._cloud_models()
        data = resp.json()
        return [m["name"] for m in data.get("models", [])] + self._cloud_models()

    @staticmethod
    def _cloud_models() -> List[str]:
        """Models of the cloud providers the user added (``@provider/model``)."""
        try:
            from grandpa.brain.engine.cloud import cloud_model_names

            return cloud_model_names()
        except Exception:  # noqa: BLE001 - a broken providers file hides them, nothing more
            logger.debug("cloud models unavailable", exc_info=True)
            return []

    def pull_model(self, model: str) -> Dict[str, Any]:
        """Pull an Ollama model through the local Ollama HTTP API."""
        payload = {"name": model, "stream": False}
        try:
            resp = self._client.post("/api/pull", json=payload)
            resp.raise_for_status()
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise self._transport_error(
                exc, model=str(payload.get("model", ""))
            ) from exc
        except httpx.HTTPStatusError as exc:
            body = exc.response.text[:500] if exc.response else ""
            raise RuntimeModelPullError(
                model, f"Ollama pull failed with {exc.response.status_code}: {body}"
            ) from exc
        try:
            data = resp.json() if resp.content else {}
        except ValueError as exc:
            raise RuntimeModelPullError(
                model, "Ollama returned an invalid pull response."
            ) from exc
        if data.get("error"):
            raise RuntimeModelPullError(model, str(data["error"]))
        return {"model": model, "status": data.get("status", "success")}

    def delete_model(self, model: str) -> Dict[str, Any]:
        """Delete an Ollama model through the local Ollama HTTP API."""
        try:
            resp = self._client.request(
                "DELETE",
                "/api/delete",
                json={"name": model},
            )
            resp.raise_for_status()
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise self._transport_error(exc, model=model) from exc
        except httpx.HTTPStatusError as exc:
            body = exc.response.text[:500] if exc.response else ""
            raise RuntimeError(
                f"Ollama delete failed with {exc.response.status_code}: {body}"
            ) from exc
        return {"model": model, "status": "deleted"}

    def health(self) -> bool:
        try:
            if not local_port_is_open(self._host):
                return False
            timeout = httpx.Timeout(
                1.0,
                connect=0.25,
                read=0.75,
                write=0.25,
                pool=0.25,
            )
            resp = self._client.get("/api/tags", timeout=timeout)
            return resp.status_code == 200
        except Exception as exc:
            logger.debug("Ollama health check failed at %s: %s", self._host, exc)
            return False

    def close(self) -> None:
        self._client.close()


def _is_model_not_found_error(status_code: int, body: str) -> bool:
    lowered = body.lower()
    return status_code == 404 or (
        "model" in lowered
        and ("not found" in lowered or "pull" in lowered or "not installed" in lowered)
    )


def _extract_ollama_error(body: str) -> str:
    try:
        parsed = json.loads(body)
    except (json.JSONDecodeError, TypeError):
        return body[:500]
    if isinstance(parsed, dict):
        error = parsed.get("error") or parsed.get("message")
        if error:
            return str(error)[:500]
    return body[:500]


def _is_model_load_error(body: str) -> bool:
    lowered = _extract_ollama_error(body).lower()
    return (
        "load" in lowered
        or "memory" in lowered
        or "allocate" in lowered
        or "runner" in lowered
    ) and any(
        marker in lowered
        for marker in (
            "memory",
            "allocate",
            "runner",
            "load model",
            "loading model",
        )
    )


def _is_low_memory_error(body: str) -> bool:
    lowered = _extract_ollama_error(body).lower()
    return any(marker in lowered for marker in _LOW_MEMORY_MARKERS)


def _format_model_load_error(model: str, body: str) -> str:
    detail = _extract_ollama_error(body)
    if _is_low_memory_error(body):
        return (
            f"Ollama could not load {model} because available memory is too low. "
            "Close memory-heavy apps or use grandpa-mini:latest."
        )
    return f"Ollama could not load {model}: {detail}"


__all__ = [
    "OllamaBackendAdapter",
    "normalize_ollama_host",
]
