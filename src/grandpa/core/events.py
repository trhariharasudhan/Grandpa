"""Grandpa's event bus: one part says "this happened", others listen.

The action layer announces every action it starts and finishes, the model
runtime announces each answer, routines announce when they begin and end, and
plugins can hook any of these by name (``on = "workflow_end"`` in a plugin's
``plugin.toml``). Listeners run in the publishing thread, in the order they
subscribed, so a listener must be quick and must not raise.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional


class EventType(str, Enum):
    """Everything that can be announced. The value is the name plugins use."""

    # the model
    INFERENCE_START = "inference_start"
    INFERENCE_END = "inference_end"
    # actions (start/end of every catalogued action)
    TOOL_CALL_START = "tool_call_start"
    TOOL_CALL_END = "tool_call_end"
    # personal memory
    MEMORY_STORE = "memory_store"
    MEMORY_RETRIEVE = "memory_retrieve"
    # the kernel's audit trail
    TRACE_STEP = "trace_step"
    # routines (``grandpa workflow``)
    WORKFLOW_START = "workflow_start"
    WORKFLOW_END = "workflow_end"
    # skills
    SKILL_EXECUTE_START = "skill_execute_start"
    SKILL_EXECUTE_END = "skill_execute_end"
    # chat / voice sessions
    SESSION_START = "session_start"
    SESSION_END = "session_end"
    # safety
    SECURITY_ALERT = "security_alert"


@dataclass(slots=True)
class Event:
    """One announcement: what happened, when (epoch seconds), and details."""

    event_type: EventType
    timestamp: float
    data: Dict[str, Any] = field(default_factory=dict)


Subscriber = Callable[[Event], None]


class EventBus:
    """Publish/subscribe, safe to use from several threads.

    With ``record_history=True`` every event is also kept in :attr:`history`,
    which tests use to see what was announced.
    """

    def __init__(self, *, record_history: bool = False) -> None:
        self._listeners: Dict[EventType, List[Subscriber]] = {}
        self._lock = threading.Lock()
        self._keep = record_history
        self._seen: List[Event] = []

    def subscribe(self, event_type: EventType, callback: Subscriber) -> None:
        with self._lock:
            self._listeners.setdefault(event_type, []).append(callback)

    def unsubscribe(self, event_type: EventType, callback: Subscriber) -> None:
        """Stop calling ``callback``; doing it twice is harmless."""
        with self._lock:
            listeners = self._listeners.get(event_type, [])
            if callback in listeners:
                listeners.remove(callback)

    def publish(
        self, event_type: EventType, data: Optional[Dict[str, Any]] = None
    ) -> Event:
        """Announce ``event_type`` to every listener and return the event."""
        event = Event(
            event_type=event_type, timestamp=time.time(), data=dict(data or {})
        )
        with self._lock:
            if self._keep:
                self._seen.append(event)
            listeners = list(self._listeners.get(event_type, ()))
        for listener in listeners:
            listener(event)
        return event

    @property
    def history(self) -> List[Event]:
        """A copy of the events kept so far (empty unless recording)."""
        with self._lock:
            return list(self._seen)

    def clear_history(self) -> None:
        with self._lock:
            self._seen.clear()


_shared: Optional[EventBus] = None
_shared_lock = threading.Lock()


def get_event_bus(*, record_history: bool = False) -> EventBus:
    """The one bus the whole process shares (made on first use)."""
    global _shared
    with _shared_lock:
        if _shared is None:
            _shared = EventBus(record_history=record_history)
        return _shared


def reset_event_bus() -> None:
    """Forget the shared bus; the next :func:`get_event_bus` makes a new one."""
    global _shared
    with _shared_lock:
        _shared = None


__all__ = [
    "Event",
    "EventBus",
    "EventType",
    "Subscriber",
    "get_event_bus",
    "reset_event_bus",
]
