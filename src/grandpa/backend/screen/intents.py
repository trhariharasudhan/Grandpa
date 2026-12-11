"""Shared screen-intent parsing for chat and voice."""

from __future__ import annotations

import re

from grandpa.backend.screen.errors import ScreenError
from grandpa.backend.screen.models import ScreenCommandResult
from grandpa.backend.screen.service import ScreenVisionService


def handle_screen_command(
    text: str, *, service: ScreenVisionService | None = None
) -> ScreenCommandResult:
    normalized = " ".join(re.sub(r"[^a-z0-9]+", " ", text.casefold()).split())
    if not normalized:
        return ScreenCommandResult("no_match", "")
    action = _match_action(normalized)
    if action is None:
        return ScreenCommandResult("no_match", "")
    if service is None:
        # The vision model (odin-eyes) answers "what's on my screen?" in a
        # sentence or two; without it the answer is the short summary below.
        from grandpa.backend.screen.eyes import look

        service = ScreenVisionService(eyes=look)
    manager = service
    try:
        if action == "capture":
            return manager.capture()
        if action == "save":
            return manager.capture(save=True)
        if action == "describe":
            return manager.describe()
        if action == "read_window":
            return manager.read_window()
        if action == "read":
            return manager.read()
        if action == "error":
            return manager.error()
        if action == "active":
            return manager.active()
        if action == "windows":
            return manager.windows()
    except ScreenError as exc:
        return ScreenCommandResult("error", str(exc), str(exc), "screen")
    return ScreenCommandResult("no_match", "")


def _match_action(normalized: str) -> str | None:
    command_groups = {
        "capture": {
            "take a screenshot",
            "take screenshot",
            "capture screen",
            "capture screenshot",
            "screenshot",
        },
        "save": {
            "save the current screenshot",
            "save current screenshot",
            "take a screenshot and save it",
            "capture and save screenshot",
        },
        "describe": {
            "can you see my screen",
            "able to see my screen",
            "you able to see my screen",
            "you see my screen",
            "see the screen",
            "check the screen",
            "can you able to see my screen",
            "can you see the screen",
            "do you see my screen",
            "are you able to see my screen",
            "see my screen",
            "look at my screen",
            "look at the screen",
            "check my screen",
            "what is on the screen",
            "what's on the screen",
            "whats on my screen",
            "what do you see on my screen",
            "what can you see on my screen",
            "tell me what is on my screen",
            "what is on my screen",
            "what s on my screen",
            "describe this screen",
            "describe my screen",
            "summarize my screen",
            "summarise my screen",
        },
        # C2: the window in front, from its own text (OCR only as a fallback).
        # "read this page" stays with browser awareness, which knows the URL.
        # grandpa.backend.local.parsers.READ_WINDOW_PHRASES is the same set (tested).
        "read_window": {
            "read the active window",
            "read active window",
            "read this window",
            "read the window",
            "read the current window",
            "read the active page",
            "read the current page",
            "read this document",
            "read this to me",
            "what does this window say",
        },
        "read": {
            "read the visible text",
            "read visible text",
            "read my screen",
            "read the screen",
        },
        "error": {
            "read this error",
            "read this error message",
            "what error is on my screen",
            "explain the visible error",
        },
        "active": {
            "what application is active",
            "which application is active",
            "what window is active",
            "what is the active window",
            "what window is open",
            "show active window",
        },
        "windows": {
            "list open windows",
            "list my open windows",
            "show open windows",
            "what windows are open",
        },
    }
    return next(
        (action for action, phrases in command_groups.items() if normalized in phrases),
        None,
    )


__all__ = ["handle_screen_command"]
