"""Grandpa's event bus: parts announce what happened, listeners hear it."""

from __future__ import annotations

import threading

from grandpa.core.events import EventBus, EventType, get_event_bus, reset_event_bus


def test_listeners_hear_only_the_kind_they_asked_for() -> None:
    bus = EventBus()
    tools: list = []
    workflows: list = []
    bus.subscribe(EventType.TOOL_CALL_START, tools.append)
    bus.subscribe(EventType.TOOL_CALL_START, lambda e: tools.append("second"))
    bus.subscribe(EventType.WORKFLOW_END, workflows.append)

    event = bus.publish(EventType.TOOL_CALL_START, {"tool": "open_app"})

    assert tools == [event, "second"]  # in the order they subscribed
    assert workflows == []
    assert event.event_type is EventType.TOOL_CALL_START
    assert event.data == {"tool": "open_app"} and event.timestamp > 0


def test_the_event_keeps_its_own_copy_of_the_data() -> None:
    sent = {"model": "odin-brain"}
    event = EventBus().publish(EventType.INFERENCE_START, sent)
    sent["model"] = "changed later"
    assert event.data["model"] == "odin-brain"


def test_unsubscribing_stops_calls_and_twice_is_harmless() -> None:
    bus = EventBus()
    heard: list = []
    bus.subscribe(EventType.SESSION_START, heard.append)
    bus.unsubscribe(EventType.SESSION_START, heard.append)
    bus.unsubscribe(EventType.SESSION_START, heard.append)
    bus.unsubscribe(EventType.SESSION_END, heard.append)  # never subscribed
    bus.publish(EventType.SESSION_START)
    assert heard == []


def test_history_is_kept_only_when_asked() -> None:
    quiet = EventBus()
    quiet.publish(EventType.MEMORY_STORE)
    assert quiet.history == []

    recording = EventBus(record_history=True)
    recording.publish(EventType.MEMORY_STORE)
    recording.publish(EventType.MEMORY_RETRIEVE)
    assert [e.event_type for e in recording.history] == [
        EventType.MEMORY_STORE,
        EventType.MEMORY_RETRIEVE,
    ]
    recording.clear_history()
    assert recording.history == []


def test_publishing_from_many_threads_loses_nothing() -> None:
    bus = EventBus(record_history=True)
    workers = [
        threading.Thread(
            target=lambda: [bus.publish(EventType.TRACE_STEP) for _ in range(200)]
        )
        for _ in range(5)
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    assert len(bus.history) == 1000


def test_event_names_are_their_plain_values() -> None:
    """Plugins name events with plain strings, so the values must not change."""
    assert EventType("workflow_end") is EventType.WORKFLOW_END
    assert EventType("security_alert") is EventType.SECURITY_ALERT


def test_one_shared_bus_until_it_is_reset() -> None:
    reset_event_bus()
    first = get_event_bus()
    assert get_event_bus() is first
    reset_event_bus()
    assert get_event_bus() is not first
