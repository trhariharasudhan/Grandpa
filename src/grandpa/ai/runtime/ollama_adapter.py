"""Grandpa's connection to Ollama, the local model server."""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import AsyncIterator, Iterator, Sequence
from typing import Any, Dict, List

import httpx

from grandpa.ai.prompt.identity import ensure_grandpa_identity
from grandpa.ai.response_cleanup import clean_assistant_response
from grandpa.ai.runtime.adapter import BackendAdapter
from grandpa.ai.runtime.exceptions import (
    RuntimeConnectionError,
    RuntimeModelLoadError,
    RuntimeModelNotFoundError,
    RuntimeModelPullError,
)
from grandpa.ai.runtime.interface import StreamChunk
from grandpa.ai.runtime.utils import (
    estimate_prompt_tokens,
    local_port_is_open,
    messages_to_dicts,
)
from grandpa.core.config import validate_ollama_num_ctx
from grandpa.core.types import Message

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
:func:`grandpa.ai.core_ai_brain.build_brain_context` for what the cache will and
will not do for a conversation.

So keep_alive is the fix for the repeated cost: the last row is the same
request after longer than Ollama's own default would have kept it, and it is
50x cheaper than the cold one. The first request of all still pays, which is
what :func:`grandpa.frontend.cli._tool_loop.warn_if_cold` is for.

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
    """Talks to Ollama's HTTP API (``/api/chat``, ``/api/tags``, ...).

    A model name starting with ``@`` belongs to a cloud provider and is handed
    to :mod:`grandpa.ai.engine.cloud`, so every caller can use one adapter.
    """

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
        self._host = normalize_ollama_host(
            host or os.environ.get("OLLAMA_HOST") or self._DEFAULT_HOST
        )
        self._timeout = resolve_ollama_timeout(timeout)
        self._keep_alive = resolve_keep_alive(keep_alive)
        self._num_ctx = validate_ollama_num_ctx(num_ctx)
        self._client = httpx.Client(
            base_url=self._host,
            timeout=httpx.Timeout(self._timeout, connect=_CONNECT_TIMEOUT),
        )
        self._last_stream_usage: Dict[str, int] = {}

    # -- building the request -----------------------------------------------------

    def _payload(
        self,
        messages: Sequence[Message],
        model: str,
        temperature: float,
        max_tokens: int,
        *,
        stream: bool,
        options: Dict[str, Any],
    ) -> Dict[str, Any]:
        """The ``/api/chat`` body. Always the same ``num_ctx`` and
        ``keep_alive``: a different context size makes Ollama reload the
        model. Thinking is off unless the caller asks for it."""
        body: Dict[str, Any] = {
            "model": model,
            "messages": _ollama_messages(messages),
            "stream": stream,
            "keep_alive": self._keep_alive,
            "options": _generation_options(
                temperature, max_tokens, {"num_ctx": self._num_ctx, **options}
            ),
            "think": options.get("think", False),
        }
        if body["think"] is None:
            del body["think"]
        if options.get("tools"):
            body["tools"] = options["tools"]
        if options.get("response_format") is not None:
            body["format"] = "json"
        return body

    # -- errors -----------------------------------------------------------------------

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

    @staticmethod
    def _refused(model: str, response: httpx.Response) -> Exception:
        """The error to raise for an HTTP error answer from Ollama."""
        body = response.text[:500]
        if _is_model_not_found_error(response.status_code, body):
            return RuntimeModelNotFoundError(
                model, f"Ollama model {model!r} is not installed."
            )
        if _is_model_load_error(body):
            return RuntimeModelLoadError(
                model,
                _format_model_load_error(model, body),
                low_memory=_is_low_memory_error(body),
            )
        return RuntimeError(
            f"Ollama returned {response.status_code}: {_extract_ollama_error(body)}"
        )

    # -- reading the answer -------------------------------------------------------------

    @staticmethod
    def _usage(done: Dict[str, Any], messages: Sequence[Message]) -> Dict[str, int]:
        """Token counts. Ollama reports 0 prompt tokens when the prompt was
        cached, so the estimate is the floor for the full size."""
        evaluated = int(done.get("prompt_eval_count", 0) or 0)
        prompt = max(evaluated, estimate_prompt_tokens(messages))
        completion = int(done.get("eval_count", 0) or 0)
        return {
            "prompt_tokens": prompt,
            "prompt_tokens_evaluated": evaluated or prompt,
            "completion_tokens": completion,
            "total_tokens": prompt + completion,
        }

    def _result(
        self,
        text: str,
        calls: List[Dict[str, Any]],
        done: Dict[str, Any],
        model: str,
        messages: Sequence[Message],
    ) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "content": clean_assistant_response(text, fallback=""),
            "usage": self._usage(done, messages),
            "model": done.get("model", model),
            "finish_reason": "stop",
            "ttft": done.get("prompt_eval_duration", 0) / 1e9,
            "engine_timing": {
                key: done[key]
                for key in (
                    "total_duration",
                    "load_duration",
                    "prompt_eval_duration",
                    "eval_duration",
                )
                if key in done
            },
        }
        if calls:
            result["tool_calls"] = [_flat_call(call, i) for i, call in enumerate(calls)]
        return result

    # -- the model's reply --------------------------------------------------------------

    def generate(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        if _is_cloud(model):
            client, name = _cloud_client(model)
            return client.generate(
                messages,
                model=name,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
        messages = ensure_grandpa_identity(messages, model)
        body = self._payload(
            messages, model, temperature, max_tokens, stream=False, options=kwargs
        )
        started = time.monotonic()
        try:
            resp = self._client.post("/api/chat", json=body)
            if resp.status_code == 400 and "tools" in body:
                # An older Ollama, or a model without tool support: ask again
                # without them rather than fail the whole turn.
                del body["tools"]
                resp = self._client.post("/api/chat", json=body)
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise self._transport_error(exc, model=model, started=started) from exc
        if resp.status_code >= 400:
            raise self._refused(model, resp)
        data = resp.json()
        message = data.get("message", {}) or {}
        return self._result(
            message.get("content", ""),
            message.get("tool_calls") or [],
            data,
            model,
            messages,
        )

    def _lines(self, body: Dict[str, Any], model: str) -> Iterator[Dict[str, Any]]:
        """The streamed JSON objects of one ``/api/chat`` call."""
        with self._client.stream("POST", "/api/chat", json=body) as resp:
            if not getattr(resp, "is_success", getattr(resp, "status_code", 200) < 400):
                resp.read()
                raise httpx.HTTPStatusError(
                    "refused", request=resp.request, response=resp
                )
            for line in resp.iter_lines():
                if not line.strip():
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    logger.debug("skipping a broken stream line from Ollama")

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        if _is_cloud(model):
            client, name = _cloud_client(model)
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
        options = {k: v for k, v in kwargs.items() if k != "tools"}
        body = self._payload(
            messages, model, temperature, max_tokens, stream=True, options=options
        )
        hidden = {"in_reasoning": False}
        try:
            for chunk in self._lines(body, model):
                piece = _visible_stream_delta(
                    (chunk.get("message", {}) or {}).get("content", ""), hidden
                )
                if piece:
                    yield piece
                if chunk.get("done"):
                    self._last_stream_usage = self._usage(chunk, messages)
                    break
        except httpx.HTTPStatusError as exc:
            raise self._refused(model, exc.response) from exc
        except httpx.RequestError as exc:
            raise RuntimeConnectionError(
                f"Ollama stream was interrupted at {self._host}"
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
        """:meth:`generate`, but the reply's text goes to ``on_text`` as it
        arrives. Anything that goes wrong before the first word falls back to
        :meth:`generate`, so streaming can only make a reply appear sooner."""
        if _is_cloud(model):
            client, name = _cloud_client(model)
            return client.generate_streaming(
                messages,
                model=name,
                on_text=on_text,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
        messages = ensure_grandpa_identity(messages, model)
        body = self._payload(
            messages, model, temperature, max_tokens, stream=True, options=kwargs
        )
        text: List[str] = []
        calls: List[Dict[str, Any]] = []
        done: Dict[str, Any] = {}
        hidden = {"in_reasoning": False}
        try:
            for chunk in self._lines(body, model):
                message = chunk.get("message", {}) or {}
                piece = _visible_stream_delta(message.get("content", ""), hidden)
                if piece:
                    text.append(piece)
                    try:
                        on_text(piece)
                    except Exception:  # noqa: BLE001 - a display never stops a reply
                        logger.debug("stream sink failed", exc_info=True)
                calls.extend(message.get("tool_calls") or [])
                if chunk.get("done"):
                    done = chunk
                    break
        except Exception:
            if text:
                raise
            return self.generate(
                messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
        return self._result("".join(text), calls, done, model, messages)

    async def stream_full(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[StreamChunk]:
        """Text pieces, tool-call fragments, and a last chunk with the finish
        reason and token counts."""
        messages = ensure_grandpa_identity(messages, model)
        body = self._payload(
            messages, model, temperature, max_tokens, stream=True, options=kwargs
        )
        async for chunk in self._run_stream(
            body, messages, retry_without_tools="tools" in body
        ):
            yield chunk

    async def _run_stream(
        self,
        payload: Dict[str, Any],
        messages: Sequence[Message],
        *,
        retry_without_tools: bool,
    ) -> AsyncIterator[StreamChunk]:
        model = str(payload.get("model", ""))
        finish: str | None = None
        hidden = {"in_reasoning": False}
        try:
            for chunk in self._lines(payload, model):
                message = chunk.get("message", {}) or {}
                piece = _visible_stream_delta(message.get("content", ""), hidden)
                if piece:
                    yield StreamChunk(content=piece)
                raw = message.get("tool_calls") or []
                if raw:
                    yield StreamChunk(
                        tool_calls=[
                            {
                                "index": i,
                                "type": "function",
                                "id": flat["id"],
                                "function": {
                                    "name": flat["name"],
                                    "arguments": flat["arguments"],
                                },
                            }
                            for i, flat in enumerate(
                                _flat_call(c, i) for i, c in enumerate(raw)
                            )
                        ]
                    )
                    finish = "tool_calls"
                if chunk.get("done"):
                    self._last_stream_usage = self._usage(chunk, messages)
                    yield StreamChunk(
                        finish_reason=finish or chunk.get("done_reason") or "stop",
                        usage=dict(self._last_stream_usage),
                    )
                    return
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 400 and retry_without_tools:
                payload.pop("tools", None)
                async for chunk in self._run_stream(
                    payload, messages, retry_without_tools=False
                ):
                    yield chunk
                return
            raise self._refused(model, exc.response) from exc
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise self._transport_error(exc, model=model) from exc

    # -- models on the server -----------------------------------------------------------

    def list_models(self) -> List[str]:
        """Installed Ollama models, then any cloud models the user added."""
        try:
            resp = self._client.get("/api/tags")
            resp.raise_for_status()
            local = [entry["name"] for entry in resp.json().get("models", [])]
        except (
            httpx.ConnectError,
            httpx.TimeoutException,
            httpx.HTTPStatusError,
        ) as exc:
            logger.warning("Could not list Ollama models at %s: %s", self._host, exc)
            local = []
        return local + self._cloud_models()

    @staticmethod
    def _cloud_models() -> List[str]:
        """Models of the cloud providers the user added (``@provider/model``)."""
        try:
            from grandpa.ai.engine.cloud import cloud_model_names

            return cloud_model_names()
        except Exception:  # noqa: BLE001 - a broken providers file hides them, nothing more
            logger.debug("cloud models unavailable", exc_info=True)
            return []

    def pull_model(self, model: str) -> Dict[str, Any]:
        """Download ``model`` into Ollama (waits until it is done)."""
        try:
            resp = self._client.post("/api/pull", json={"name": model, "stream": False})
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise self._transport_error(exc, model=model) from exc
        if resp.status_code >= 400:
            raise RuntimeModelPullError(
                model, f"Ollama pull failed with {resp.status_code}: {resp.text[:500]}"
            )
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
        """Remove ``model`` from Ollama."""
        try:
            resp = self._client.request("DELETE", "/api/delete", json={"name": model})
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise self._transport_error(exc, model=model) from exc
        if resp.status_code >= 400:
            raise RuntimeError(
                f"Ollama delete failed with {resp.status_code}: {resp.text[:500]}"
            )
        return {"model": model, "status": "deleted"}

    def health(self) -> bool:
        """A quick yes/no: is something listening, and does it answer?"""
        if not local_port_is_open(self._host):
            return False
        quick = httpx.Timeout(1.0, connect=0.25, read=0.75, write=0.25, pool=0.25)
        try:
            return self._client.get("/api/tags", timeout=quick).status_code == 200
        except Exception as exc:  # noqa: BLE001
            logger.debug("Ollama health check failed at %s: %s", self._host, exc)
            return False

    def close(self) -> None:
        self._client.close()


def _is_cloud(model: str) -> bool:
    return model.startswith("@")


def _cloud_client(model: str):
    from grandpa.ai.engine.cloud import client_for

    return client_for(model)


def _ollama_messages(messages: Sequence[Message]) -> List[Dict[str, Any]]:
    """Chat JSON, with tool-call arguments as objects: Ollama wants a dict
    where the chat-completions format has a JSON string."""
    out = messages_to_dicts(messages)
    for message in out:
        for call in message.get("tool_calls", ()):
            function = call.get("function", {})
            if isinstance(function.get("arguments"), str):
                try:
                    function["arguments"] = json.loads(function["arguments"])
                except (json.JSONDecodeError, TypeError):
                    pass
    return out


def _flat_call(call: Dict[str, Any], index: int) -> Dict[str, Any]:
    """Ollama's tool call as ``{"id", "name", "arguments"}`` with the
    arguments as a JSON string, the shape every caller expects."""
    function = call.get("function", {}) or {}
    arguments = function.get("arguments", "{}")
    return {
        "id": call.get("id", f"call_{index}"),
        "name": function.get("name", ""),
        "arguments": json.dumps(arguments)
        if isinstance(arguments, dict)
        else str(arguments),
    }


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
