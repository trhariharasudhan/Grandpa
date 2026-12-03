"""The few data shapes every part of Grandpa passes around.

A chat turn is a list of :class:`Message`. A model the assistant can use is a
:class:`ModelSpec`. The roles and the tool-call shape follow the common
chat-completions format, so the same objects go to Ollama, a cloud model or
Grandpa's own local API without conversion.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence


class Role(str, Enum):
    """Who wrote a message."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass(slots=True)
class ToolCall:
    """The model asking for one action; ``arguments`` is a JSON string."""

    id: str
    name: str
    arguments: str


@dataclass(slots=True)
class Message:
    """One message in a conversation."""

    role: Role
    content: str = ""
    name: Optional[str] = None
    tool_calls: Optional[List[ToolCall]] = None
    tool_call_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


CONVERSATION_WINDOW_MESSAGES = 8
"""How many prior messages a conversational turn carries -- four exchanges.

Shared so the chat CLI and the panel answer a follow-up the same way. They did
not: chat sent the model one message and nothing else, so an answer to the
assistant's own question read as a new topic, while the voice path sent its
whole unbounded history.

Four exchanges, because both halves of that were measured. Zero history
reproduces the defect exactly -- asked for weather, told "which city or
region", answered "salem", the reply was "Hello, Salem! How can I assist you
today?" -- and two exchanges already resolve it:

    pairs  prompt tok  what it answered
        0         462  Hello, Salem! How can I assist you today?
        2         604  I don't have access to live weather data, so I can't
                       provide current conditions for Salem.
        4         745  (same, in context)
       10        1170  (in context, and volunteering extra geography)

The cost is ~71 prompt tokens per exchange, which on this CPU-only machine is
roughly 0.5-1.5s of prompt evaluation at the 48-130 tok/s rates measured for
it. Four is two more than the defect needs and still under 300 added tokens;
ten buys nothing a follow-up uses. The number is deliberately small because
this path already pays ~20s a turn and prompt evaluation scales with length.
"""


@dataclass(slots=True)
class ModelSpec:
    """A model Grandpa knows about: where it runs, how big it is, what it can do.

    ``backend`` is ``"local"`` for Ollama/native models and a provider name for
    cloud ones. Sizes are in billions of parameters; ``context_length`` is in
    tokens. ``quantization`` is a plain label such as ``"q4_k_m"`` or
    ``"none"``.
    """

    model_id: str
    name: str
    version: str = "latest"
    family: str = ""
    provider: str = ""
    backend: str = "local"
    status: str = "available"
    capabilities: Sequence[str] = ("chat",)
    supported_engines: Sequence[str] = ()
    parameter_count_b: float = 0.0
    active_parameter_count_b: Optional[float] = None
    context_length: int = 0
    quantization: str = "none"
    min_vram_gb: float = 0.0
    requires_api_key: bool = False
    local_path: Optional[str] = None
    size_bytes: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def display_name(self) -> str:
        return self.name

    @property
    def tag(self) -> str:
        return self.version

    @property
    def capability(self) -> str:
        """The main thing the model is for (its first capability)."""
        return self.capabilities[0] if self.capabilities else "chat"

    def to_dict(self) -> Dict[str, Any]:
        """Plain-JSON form, with the alias properties included."""
        out = asdict(self)
        out["capabilities"] = list(self.capabilities)
        out["supported_engines"] = list(self.supported_engines)
        out["metadata"] = dict(self.metadata)
        out.update(
            display_name=self.display_name, tag=self.tag, capability=self.capability
        )
        return out


__all__ = [
    "CONVERSATION_WINDOW_MESSAGES",
    "Message",
    "ModelSpec",
    "Role",
    "ToolCall",
]
