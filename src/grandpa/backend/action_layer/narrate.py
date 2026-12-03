"""What Grandpa is doing right now, in plain words, for the "working" line.

The tool loop calls :func:`report` at each stage of a turn: reading the
message, before each action (with what the action is for), and when it goes
back to the model with results. An interface that wants to show this sets a
per-thread sink with :func:`set_status_sink`; without one nothing happens.
"""

from __future__ import annotations

import threading
from typing import Any, Callable, Mapping

_sink = threading.local()


def set_status_sink(sink: Callable[[str], None] | None) -> None:
    """Send this thread's status lines to ``sink`` (None: off)."""
    _sink.fn = sink


def report(line: str) -> None:
    sink = getattr(_sink, "fn", None)
    if sink is None:
        return
    try:
        sink(line)
    except Exception:  # noqa: BLE001 - a display never stops a turn
        pass


def _short(value: Any, limit: int = 48) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _first(parameters: Mapping[str, Any], *keys: str) -> str:
    for key in keys:
        value = parameters.get(key)
        if value not in (None, "", [], {}):
            return _short(value)
    return ""


# action name fragment -> (sentence with {x}, sentence without, parameter keys)
_PHRASES: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("web_search", "Searching the web for “{x}”", "Searching the web", ("query", "q")),
    ("news", "Looking up news about {x}", "Looking up the news", ("query", "topic")),
    (
        "weather",
        "Checking the weather in {x}",
        "Checking the weather",
        ("city", "location"),
    ),
    (
        "browser_open",
        "Opening {x} in the browser",
        "Opening the browser",
        ("url", "site"),
    ),
    ("browser", "Reading {x}", "Using the browser", ("url",)),
    ("datetime", "", "Checking the date and time", ()),
    (
        "volume",
        "Setting the volume to {x}",
        "Changing the volume",
        ("level", "percent"),
    ),
    (
        "brightness",
        "Setting the brightness to {x}",
        "Changing the brightness",
        ("level", "percent"),
    ),
    ("app_open", "Opening {x}", "Opening an app", ("name", "app")),
    ("app_close", "Closing {x}", "Closing an app", ("name", "app")),
    ("app", "Looking for {x}", "Working with apps", ("name", "app", "query")),
    (
        "file_search",
        "Looking for files named {x}",
        "Looking for files",
        ("query", "name", "pattern"),
    ),
    ("file", "Reading {x}", "Looking at files", ("path", "name")),
    ("folder", "Opening {x}", "Looking at folders", ("path", "name")),
    ("screen", "", "Looking at the screen", ()),
    (
        "reminder",
        "Setting a reminder: {x}",
        "Working on reminders",
        ("text", "message", "title"),
    ),
    ("note", "Saving a note: {x}", "Working on notes", ("text", "title")),
    (
        "memory",
        "Checking what I remember about {x}",
        "Checking what I remember",
        ("query", "topic"),
    ),
    ("gmail", "", "Checking Gmail", ()),
    ("calendar", "", "Checking the calendar", ()),
    ("battery", "", "Checking the battery", ()),
    ("system", "", "Checking this PC", ()),
)


def describe(action: str, parameters: Mapping[str, Any] | None = None) -> str:
    """One plain sentence for an action about to run."""
    parameters = parameters or {}
    for fragment, with_value, without, keys in _PHRASES:
        if fragment in action:
            value = _first(parameters, *keys) if keys else ""
            return with_value.format(x=value) if value and with_value else without
    return f"Running {action.replace('_', ' ')}"


__all__ = ["describe", "report", "set_status_sink"]
