"""The shared data shapes."""

from __future__ import annotations

import json

from grandpa.core.types import (
    CONVERSATION_WINDOW_MESSAGES,
    Message,
    ModelSpec,
    Role,
    ToolCall,
)


def test_roles_use_the_chat_completion_names() -> None:
    assert [r.value for r in Role] == ["system", "user", "assistant", "tool"]


def test_a_message_defaults_to_plain_text() -> None:
    msg = Message(role=Role.USER, content="hi")
    assert msg.tool_calls is None
    assert msg.tool_call_id is None
    assert msg.metadata == {}


def test_a_message_can_carry_tool_calls() -> None:
    call = ToolCall(id="1", name="volume_set", arguments='{"level": 30}')
    msg = Message(role=Role.ASSISTANT, tool_calls=[call])
    assert json.loads(msg.tool_calls[0].arguments) == {"level": 30}


def test_metadata_is_not_shared_between_messages() -> None:
    a, b = Message(role=Role.USER), Message(role=Role.USER)
    a.metadata["x"] = 1
    assert b.metadata == {}


def test_the_conversation_window_is_four_exchanges() -> None:
    assert CONVERSATION_WINDOW_MESSAGES == 8


def test_model_spec_defaults() -> None:
    spec = ModelSpec(model_id="qwen2.5:3b", name="Qwen 2.5 3B")
    assert spec.backend == "local"
    assert spec.quantization == "none"
    assert spec.capability == "chat"
    assert spec.display_name == "Qwen 2.5 3B"
    assert spec.tag == "latest"


def test_model_spec_to_dict_is_json_safe() -> None:
    spec = ModelSpec(
        model_id="m",
        name="M",
        capabilities=("chat", "tools"),
        supported_engines=("ollama",),
        metadata={"a": 1},
    )
    data = spec.to_dict()
    json.dumps(data)
    assert data["capabilities"] == ["chat", "tools"]
    assert data["supported_engines"] == ["ollama"]
    assert data["capability"] == "chat"
    assert data["display_name"] == "M"
