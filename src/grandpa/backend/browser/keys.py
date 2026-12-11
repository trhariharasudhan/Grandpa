"""Web control by the browser's own keyboard shortcuts.

"next tab", "zoom in", "pause the video": each becomes an automation spec that
first brings the user's browser to the front and then presses the browser's
shortcut, so the keys never land in another window. The specs run through
``desktop/control/automation`` and so through the action layer's input gate
(blocked keys, confirmation, cooldown) like every other synthetic input.

Which browser: the Windows default (the ``http`` handler the user picked),
else Chrome. Only names the window service can focus are returned.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass

# ProgId prefix of the default http handler -> the name the window service
# focuses (the process name without .exe).
_PROGIDS = (
    ("ChromeHTML", "chrome"),
    ("MSEdgeHTM", "msedge"),
    ("MSEdgeBHTML", "msedge"),
    ("FirefoxURL", "firefox"),
    ("BraveHTML", "brave"),
    ("OperaStable", "opera"),
    ("VivaldiHTM", "vivaldi"),
)
DEFAULT_BROWSER = "chrome"
_NAMES = {
    "chrome": "Chrome",
    "msedge": "Edge",
    "firefox": "Firefox",
    "brave": "Brave",
    "opera": "Opera",
    "vivaldi": "Vivaldi",
}


def browser_process() -> str:
    """The default browser's process name, e.g. ``"chrome"`` or ``"msedge"``."""
    if sys.platform != "win32":
        return DEFAULT_BROWSER
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice",
        )
        with key:
            prog_id = str(winreg.QueryValueEx(key, "ProgId")[0])
    except OSError:
        return DEFAULT_BROWSER
    for prefix, name in _PROGIDS:
        if prog_id.startswith(prefix):
            return name
    return DEFAULT_BROWSER


def browser_label(process: str | None = None) -> str:
    return _NAMES.get(process or browser_process(), "the browser")


@dataclass(frozen=True)
class WebKey:
    keys: str
    message: str


# Exact phrases -> the shortcut and what Grandpa says. Every browser on
# Windows shares these; the video keys are YouTube's (k, m, f, j, l).
_EXACT: dict[str, WebKey] = {}


def _add(phrases: tuple[str, ...], keys: str, message: str) -> None:
    for phrase in phrases:
        _EXACT[phrase] = WebKey(keys, message)


_add(
    ("next tab", "go to next tab", "switch to next tab", "next browser tab"),
    "ctrl+tab",
    "Next tab.",
)
_add(
    (
        "previous tab",
        "go to previous tab",
        "last tab i was on",
        "switch to previous tab",
        "prev tab",
    ),
    "ctrl+shift+tab",
    "Previous tab.",
)
_add(("go to last tab", "last tab", "switch to last tab"), "ctrl+9", "Last tab.")
_add(
    ("close this tab", "close tab", "close the tab", "close current tab"),
    "ctrl+w",
    "Closed the tab.",
)
_add(("zoom in", "zoom in the page", "make the page bigger"), "ctrl+add", "Zoomed in.")
_add(
    ("zoom out", "zoom out the page", "make the page smaller"),
    "ctrl+subtract",
    "Zoomed out.",
)
_add(("reset zoom", "normal zoom", "zoom to 100"), "ctrl+0", "Zoom reset.")
_add(
    (
        "bookmark this page",
        "bookmark this",
        "add a bookmark",
        "save this page as a bookmark",
    ),
    "ctrl+d",
    "Opened the bookmark box.",
)
_add(
    ("full screen", "fullscreen", "go full screen", "exit full screen"),
    "f11",
    "Toggled full screen.",
)
# Only "browser ..." here: "show my downloads" is the Downloads folder.
_add(("open browser history", "browser history"), "ctrl+h", "Opened history.")
_add(("open browser downloads", "browser downloads"), "ctrl+j", "Opened downloads.")
_add(
    ("scroll to top", "go to top of the page", "top of the page"),
    "home",
    "Top of the page.",
)
_add(
    ("scroll to bottom", "go to bottom of the page", "bottom of the page"),
    "end",
    "Bottom of the page.",
)
_add(("page down", "next page down"), "pagedown", "Page down.")
_add(("page up",), "pageup", "Page up.")
# Video (the browser's media session; YouTube's own keys for the rest).
_add(
    (
        "pause the video",
        "pause video",
        "play the video",
        "play video",
        "resume the video",
        "pause youtube",
        "resume video",
    ),
    "playpause",
    "Play/pause.",
)
_add(
    (
        "mute the video",
        "unmute the video",
        "mute video",
        "unmute video",
        "mute youtube",
    ),
    "m",
    "Toggled video sound.",
)
_add(
    ("video full screen", "full screen the video", "make the video full screen"),
    "f",
    "Toggled video full screen.",
)
_add(
    ("skip forward", "forward 10 seconds", "skip 10 seconds"),
    "l",
    "Forward 10 seconds.",
)
_add(("go back 10 seconds", "rewind", "back 10 seconds"), "j", "Back 10 seconds.")
_add(("next video", "play next video", "skip this video"), "shift+n", "Next video.")

_TAB_NUMBER = re.compile(
    r"(?:go to|switch to|open) (?:the )?(?:tab (\d)|(first|second|third|fourth|fifth|sixth|seventh|eighth) tab)"
)
_ORDINALS = {
    "first": 1,
    "second": 2,
    "third": 3,
    "fourth": 4,
    "fifth": 5,
    "sixth": 6,
    "seventh": 7,
    "eighth": 8,
}


def web_key(command: str) -> WebKey | None:
    """The shortcut for a spoken web command, or None."""
    command = command.strip().casefold().rstrip(".!?")
    if command in _EXACT:
        return _EXACT[command]
    match = _TAB_NUMBER.fullmatch(command)
    if match:
        number = int(match.group(1)) if match.group(1) else _ORDINALS[match.group(2)]
        if 1 <= number <= 8:
            return WebKey(f"ctrl+{number}", f"Tab {number}.")
    return None


def web_key_spec(key: WebKey, process: str | None = None) -> str:
    """The automation chain: bring the browser forward, then press the keys."""
    return f"focus|{process or browser_process()}||hotkey|{key.keys}"


# --- YouTube --------------------------------------------------------------------

_YOUTUBE = (
    re.compile(r"(?:play|put on) (.+?) (?:on|in) youtube"),
    re.compile(r"search (?:for )?(.+?) (?:on|in) youtube"),
    re.compile(r"youtube (?:search )?(?:for )?(.+)"),
    re.compile(r"find (.+?) (?:on|in) youtube"),
)


def youtube_query(command: str) -> tuple[str, bool] | None:
    """``(query, wants_play)`` for a YouTube request, else None."""
    command = command.strip().casefold().rstrip(".!?")
    for pattern in _YOUTUBE:
        match = pattern.fullmatch(command)
        if match:
            query = match.group(1).strip()
            if query and query not in {"it", "this", "something"}:
                return query, command.startswith(("play", "put on"))
    return None


__all__ = [
    "WebKey",
    "browser_label",
    "browser_process",
    "web_key",
    "web_key_spec",
    "youtube_query",
]
