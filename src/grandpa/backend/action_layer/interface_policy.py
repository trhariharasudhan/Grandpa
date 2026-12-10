"""Which Grandpa front end may control the PC.

Product rule (Captain, 2026-12-10): the terminal chat and the desktop app are
an AI to talk to, like any chat assistant. Controlling the PC -- opening apps,
windows, files, the browser, the keyboard and mouse, the system -- belongs to
the orb ring and the 3D character (the paid tiers), which run by voice.

The front end that started the process says which it is, through the
``GRANDPA_INTERFACE`` environment variable (inherited by anything it starts):

* ``chat``    -- terminal chat, ``grandpa do``, the desktop app: talk, memory,
  notes, reminders, web search, mail and calendar; no PC control.
* ``control`` -- orb, character, voice, the background server: everything the
  action layer allows (each action still asks first when its risk says so).

Unset means ``control``, so tools and tests that call the action layer directly
behave as before. The executor enforces this, and the model is not even
offered the tools it may not use.
"""

from __future__ import annotations

import os

ENV = "GRANDPA_INTERFACE"
CHAT = "chat"
CONTROL = "control"

# Subjects a chat-only front end keeps: none of them drive the PC.
CHAT_DOMAINS: frozenset[str] = frozenset(
    {"memory", "notes", "reminders", "web", "clock", "calendar", "mail"}
)

NOT_HERE = "not_in_this_interface"
NOT_HERE_MESSAGE = (
    "I don't control the PC from the terminal or the app; here I just chat. "
    "To have me open apps, files or the browser, use the orb (Grandpa Pro)."
)


def current() -> str:
    value = os.environ.get(ENV, "").strip().lower()
    return CHAT if value == CHAT else CONTROL


def set_interface(name: str) -> None:
    """Called once by the front end that starts the process."""
    os.environ[ENV] = CHAT if name == CHAT else CONTROL


def allowed(action: str) -> bool:
    """May the current front end run this catalogued action?"""
    if current() != CHAT:
        return True
    from grandpa.backend.action_layer.catalogue import domain_of

    return domain_of(action) in CHAT_DOMAINS


__all__ = [
    "CHAT",
    "CHAT_DOMAINS",
    "CONTROL",
    "ENV",
    "NOT_HERE",
    "NOT_HERE_MESSAGE",
    "allowed",
    "current",
    "set_interface",
]
