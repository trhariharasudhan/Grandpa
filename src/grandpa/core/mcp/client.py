"""Talk to an MCP server: start it, list its tools, call one.

MCP (Model Context Protocol) servers speak JSON-RPC 2.0. Over stdio each
message is one line of JSON. A session is: ``initialize`` -> the
``notifications/initialized`` notice -> ``tools/list`` / ``tools/call``.

A *channel* carries the messages. :class:`StdioChannel` runs the server as a
child process; tests pass their own channel with the same three methods.
"""

from __future__ import annotations

import itertools
import json
import os
import queue
import subprocess
import threading
from dataclasses import dataclass, field
from typing import Any, Protocol

PROTOCOL_VERSION = "2025-06-18"
CLIENT_INFO = {"name": "grandpa", "version": "1"}


class McpError(RuntimeError):
    """The server answered with a JSON-RPC error."""

    def __init__(self, message: str, code: int = 0) -> None:
        super().__init__(message)
        self.code = code


class McpTimeout(McpError):
    """The server did not answer in time."""


class Channel(Protocol):
    def request(self, method: str, params: dict[str, Any]) -> dict[str, Any]: ...

    def notify(self, method: str, params: dict[str, Any]) -> None: ...

    def close(self) -> None: ...


@dataclass(frozen=True)
class ToolInfo:
    name: str
    description: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)


class StdioChannel:
    """A server process; one JSON message per line on its stdin and stdout."""

    def __init__(
        self,
        command: list[str],
        *,
        timeout: float = 30.0,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        if not command:
            raise ValueError("an MCP server needs a command")
        self.timeout = timeout
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        self._proc = subprocess.Popen(  # noqa: S603 - the user's own configured server
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=cwd,
            env=env,
            text=True,
            encoding="utf-8",
            bufsize=1,
            creationflags=flags,
        )
        self._ids = itertools.count(1)
        self._answers: dict[int, queue.Queue] = {}
        self._lock = threading.Lock()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        assert self._proc.stdout is not None
        for line in self._proc.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue  # servers may print noise; only JSON counts
            if not isinstance(message, dict) or "method" in message:
                continue  # notices and the server's own requests are not answers
            box = self._answers.get(message.get("id"))
            if box is not None:
                box.put(message)

    def _send(self, message: dict[str, Any]) -> None:
        assert self._proc.stdin is not None
        with self._lock:
            self._proc.stdin.write(json.dumps(message) + "\n")
            self._proc.stdin.flush()

    def request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        number = next(self._ids)
        box: queue.Queue = queue.Queue(maxsize=1)
        self._answers[number] = box
        try:
            self._send(
                {"jsonrpc": "2.0", "id": number, "method": method, "params": params}
            )
            try:
                answer = box.get(timeout=self.timeout)
            except queue.Empty as exc:
                raise McpTimeout(f"no answer to {method} in {self.timeout:g}s") from exc
        finally:
            self._answers.pop(number, None)
        if "error" in answer:
            error = answer["error"] or {}
            raise McpError(
                str(error.get("message", "error")), int(error.get("code", 0))
            )
        return answer.get("result") or {}

    def notify(self, method: str, params: dict[str, Any]) -> None:
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    def close(self) -> None:
        if self._proc.poll() is None:
            try:
                if self._proc.stdin:
                    self._proc.stdin.close()
                self._proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                self._proc.kill()


class McpClient:
    """One session with one server."""

    def __init__(self, channel: Channel) -> None:
        self.channel = channel
        self.server_info: dict[str, Any] = {}

    def initialize(self) -> dict[str, Any]:
        result = self.channel.request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": CLIENT_INFO,
            },
        )
        self.server_info = result.get("serverInfo", {}) or {}
        self.channel.notify("notifications/initialized", {})
        return result

    def list_tools(self) -> list[ToolInfo]:
        tools: list[ToolInfo] = []
        cursor: str | None = None
        while True:
            result = self.channel.request(
                "tools/list", {"cursor": cursor} if cursor else {}
            )
            for item in result.get("tools", []) or []:
                tools.append(
                    ToolInfo(
                        name=str(item.get("name", "")),
                        description=str(item.get("description", "") or ""),
                        parameters=dict(item.get("inputSchema") or {}),
                    )
                )
            cursor = result.get("nextCursor")
            if not cursor:
                return tools

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self.channel.request(
            "tools/call", {"name": name, "arguments": arguments}
        )

    def close(self) -> None:
        self.channel.close()


__all__ = [
    "PROTOCOL_VERSION",
    "Channel",
    "McpClient",
    "McpError",
    "McpTimeout",
    "StdioChannel",
    "ToolInfo",
]
