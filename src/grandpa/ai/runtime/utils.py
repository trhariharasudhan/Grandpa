"""Small helpers shared by the backends: message JSON, a size estimate,
and a quick check that a local server is listening."""

from __future__ import annotations

import select
import socket
from collections.abc import Sequence
from typing import Any, Dict, List
from urllib.parse import urlparse

from grandpa.core.types import Message

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def _call_dict(call: Any) -> Dict[str, Any]:
    return {
        "id": call.id,
        "type": "function",
        "function": {"name": call.name, "arguments": call.arguments},
    }


def messages_to_dicts(messages: Sequence[Message]) -> List[Dict[str, Any]]:
    """Messages in the chat-completions JSON shape every backend accepts.
    Empty optional fields are left out."""
    payload: List[Dict[str, Any]] = []
    for message in messages:
        item: Dict[str, Any] = {"role": message.role.value, "content": message.content}
        optional = {
            "name": message.name,
            "tool_call_id": message.tool_call_id,
            "tool_calls": [_call_dict(c) for c in message.tool_calls or ()],
        }
        item.update({key: value for key, value in optional.items() if value})
        payload.append(item)
    return payload


def estimate_prompt_tokens(messages: Sequence[Message]) -> int:
    """Rough prompt size: about four characters per token, plus a few tokens
    of framing per message. Good enough to warn before a slow first reply."""
    characters = sum(len(message.content) for message in messages)
    return max(1, characters // 4 + 4 * len(messages))


def local_port_is_open(base_url: str, timeout: float = 0.25) -> bool:
    """Return whether a local HTTP base URL has a listening TCP port."""
    parsed = urlparse(base_url)
    host = parsed.hostname
    if not host or host not in _LOCAL_HOSTS:
        return True

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return False

    for family, socktype, proto, _, sockaddr in addresses:
        sock = socket.socket(family, socktype, proto)
        try:
            sock.setblocking(False)
            err = sock.connect_ex(sockaddr)
            if err == 0:
                return True
            _, writable, _ = select.select([], [sock], [], timeout)
            if writable:
                err = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                if err == 0:
                    return True
        except OSError:
            continue
        finally:
            sock.close()
    return False


__all__ = ["estimate_prompt_tokens", "local_port_is_open", "messages_to_dicts"]
