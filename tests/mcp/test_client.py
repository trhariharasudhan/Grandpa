"""The MCP client against a real stdio server process (tests/mcp/fake_stdio_server.py)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from grandpa.core.mcp.client import McpClient, McpError, McpTimeout, StdioChannel

REAL = pytest.mark.real_actions(
    reason="starts tests/mcp/fake_stdio_server.py, which only echoes JSON"
)

FAKE_SERVER = str(Path(__file__).with_name("fake_stdio_server.py"))


@pytest.fixture
def client():
    session = McpClient(StdioChannel([sys.executable, FAKE_SERVER], timeout=5))
    yield session
    session.close()


@REAL
def test_a_session_starts_and_lists_tools(client):
    info = client.initialize()
    assert info["serverInfo"]["name"] == "fake"
    names = [tool.name for tool in client.list_tools()]
    assert names == ["echo", "slow", "fail", "secret"]
    echo = client.list_tools()[0]
    assert echo.parameters["required"] == ["text"]


@REAL
def test_a_call_returns_the_servers_content_past_its_noise(client):
    client.initialize()
    result = client.call_tool("echo", {"text": "hi"})
    assert result["content"][0]["text"] == "echo:hi"


@REAL
def test_a_tool_error_is_a_result_not_an_exception(client):
    client.initialize()
    assert client.call_tool("fail", {})["isError"] is True


@REAL
def test_an_unknown_method_raises_with_the_code():
    channel = StdioChannel([sys.executable, FAKE_SERVER], timeout=5)
    try:
        with pytest.raises(McpError) as caught:
            channel.request("nope/nothing", {})
        assert caught.value.code == -32601
    finally:
        channel.close()


@REAL
def test_a_slow_tool_times_out():
    # Starting Python can take seconds on a busy Windows laptop, so the
    # start-up gets time; only the tool call is held to the short timeout.
    session = McpClient(StdioChannel([sys.executable, FAKE_SERVER], timeout=15))
    try:
        session.initialize()
        session.channel.timeout = 0.5
        with pytest.raises(McpTimeout):
            session.call_tool("slow", {"seconds": 3})
    finally:
        session.close()


def test_an_empty_command_is_refused():
    with pytest.raises(ValueError):
        StdioChannel([])
