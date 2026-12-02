"""The one shape every model backend has, so the rest of Grandpa never
cares whether a reply comes from Ollama, a GGUF file, a cloud provider or
the PC across the room.

A backend answers a list of :class:`~grandpa.core.types.Message` in two
ways: all at once (:meth:`ModelRuntime.generate`, a dict with ``content``,
``model``, ``usage`` and maybe ``tool_calls``) or piece by piece
(:meth:`ModelRuntime.stream`). It can also say which models it has and
whether it is up.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

from grandpa.core.types import Message


@dataclass(slots=True)
class StreamChunk:
    """A piece of a streamed reply: some text, tool calls, or the end."""

    content: Optional[str] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    finish_reason: Optional[str] = None
    usage: Optional[Dict[str, Any]] = None
    content_blocks: Optional[List[Dict[str, Any]]] = None
    tool_results: Optional[List[Dict[str, Any]]] = None


@dataclass(slots=True)
class ResponseFormat:
    """Ask for JSON back; ``schema`` narrows it to one shape."""

    type: str = "json_object"
    schema: Optional[Dict[str, Any]] = None


class ModelRuntime(ABC):
    """A model backend. Subclasses fill in the five abstract methods."""

    runtime_id: str
    is_cloud: bool = False

    # -- the reply -----------------------------------------------------------

    @abstractmethod
    def generate(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """The whole reply: ``{"content", "model", "usage", ["tool_calls"]}``.
        ``kwargs`` may carry ``tools`` and ``response_format``."""

    @abstractmethod
    async def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        """The reply as text pieces, in order."""
        yield ""  # pragma: no cover

    async def stream_full(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[StreamChunk]:
        """Like :meth:`stream`, wrapped in :class:`StreamChunk` and ending with
        a ``finish_reason``. Backends that stream tool calls override it."""
        async for piece in self.stream(
            messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs,
        ):
            yield StreamChunk(content=piece)
        yield StreamChunk(finish_reason="stop")

    # -- the backend -----------------------------------------------------------

    @abstractmethod
    def list_models(self) -> List[str]:
        """Names of the models this backend can run now."""

    @abstractmethod
    def health(self) -> bool:
        """True when the backend answers."""

    def prepare(self, model: str) -> None:
        """Load ``model`` ahead of the first message (optional)."""

    def close(self) -> None:
        """Let go of connections and files (optional)."""


class BackendAdapter(ModelRuntime, ABC):
    """A :class:`ModelRuntime` named by ``adapter_name`` (``"ollama"``,
    ``"native"``): that name is its ``runtime_id``."""

    adapter_name: str = "backend"

    @property
    def runtime_id(self) -> str:  # type: ignore[override]
        return self.adapter_name


__all__ = ["BackendAdapter", "ModelRuntime", "ResponseFormat", "StreamChunk"]
