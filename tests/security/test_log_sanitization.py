"""Keys and tokens never reach a log line."""

from __future__ import annotations

import logging

import pytest

from grandpa.frontend.cli.log_config import SanitizingFormatter


def _formatted(message: str) -> str:
    record = logging.LogRecord("grandpa", logging.INFO, "", 0, message, (), None)
    return SanitizingFormatter("%(message)s").format(record)


@pytest.mark.parametrize(
    "secret",
    [
        "sk-proj-abc123def456ghi789jkl012mno345pqr678stu",  # OpenAI
        "AKIAIOSFODNN7EXAMPLE",  # AWS
        "xoxb-1234-5678-abcdefghij",  # Slack
    ],
)
def test_a_secret_in_a_message_is_hidden(secret) -> None:
    line = _formatted(f"connecting with {secret} now")
    assert secret not in line
    assert line.startswith("connecting with") and line.endswith("now")


def test_an_ordinary_message_is_left_alone() -> None:
    assert _formatted("Server started on port 8000") == "Server started on port 8000"


def test_engines_say_whether_they_send_messages_away() -> None:
    from grandpa.ai.engine.contract import InferenceEngine
    from grandpa.ai.engine.ollama import OllamaEngine

    assert InferenceEngine.is_cloud is False  # local unless an engine says so
    assert OllamaEngine.is_cloud is False
