"""Read-only browser awareness for Grandpa."""

from grandpa.actions.browser_awareness.analyzer import BrowserPageAnalyzer
from grandpa.actions.browser_awareness.automation import (
    BrowserAwareness,
    execute_awareness,
    handle_browser_awareness_command,
)
from grandpa.actions.browser_awareness.capture import BrowserPageCapture
from grandpa.actions.browser_awareness.models import (
    BrowserAwarenessAction,
    BrowserAwarenessResult,
    BrowserPageSnapshot,
)
from grandpa.actions.browser_awareness.parser import BrowserAwarenessParser

__all__ = [
    "BrowserAwareness",
    "BrowserAwarenessAction",
    "BrowserAwarenessParser",
    "BrowserAwarenessResult",
    "BrowserPageAnalyzer",
    "BrowserPageCapture",
    "BrowserPageSnapshot",
    "execute_awareness",
    "handle_browser_awareness_command",
]
