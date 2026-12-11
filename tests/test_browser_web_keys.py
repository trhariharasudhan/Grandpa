"""Orb web control: tabs, zoom, video keys and YouTube, by the browser's shortcuts."""

from __future__ import annotations

import pytest

from grandpa.backend.browser import keys
from grandpa.backend.desktop.control.automation import is_blocked_hotkey
from grandpa.backend.local import parsers


@pytest.fixture(autouse=True)
def chrome(monkeypatch):
    monkeypatch.setattr(keys, "browser_process", lambda: "chrome")


@pytest.mark.parametrize(
    ("phrase", "keys_pressed"),
    [
        ("next tab", "ctrl+tab"),
        ("previous tab", "ctrl+shift+tab"),
        ("go to tab 3", "ctrl+3"),
        ("go to the second tab", "ctrl+2"),
        ("close this tab", "ctrl+w"),
        ("zoom in", "ctrl+add"),
        ("zoom out", "ctrl+subtract"),
        ("bookmark this page", "ctrl+d"),
        ("pause the video", "playpause"),
        ("mute the video", "m"),
        ("next video", "shift+n"),
        ("scroll to bottom", "end"),
    ],
)
def test_web_commands_focus_the_browser_then_press(phrase, keys_pressed) -> None:
    result = parsers._parse_browser_action(phrase)
    assert result.status == "handled" and result.kind == "automation"
    assert result.target == f"focus|chrome||hotkey|{keys_pressed}"
    assert not is_blocked_hotkey(keys_pressed)


def test_tab_numbers_out_of_range_are_not_guessed() -> None:
    assert keys.web_key("go to tab 9") is None
    assert keys.web_key("hello there") is None


@pytest.mark.parametrize(
    ("phrase", "query", "plays"),
    [
        ("play lofi music on youtube", "lofi music", True),
        ("search cats on youtube", "cats", False),
        ("youtube arijit songs", "arijit songs", False),
        ("find python tutorial on youtube", "python tutorial", False),
    ],
)
def test_youtube_requests_open_youtube_results(phrase, query, plays) -> None:
    assert keys.youtube_query(phrase) == (query, plays)
    result = parsers._parse_browser_action(phrase)
    assert result.target.startswith("https://www.youtube.com/results?search_query=")
    assert "google" not in result.target


def test_google_search_drops_on_google() -> None:
    result = parsers._parse_browser_action("search python on google")
    assert result.target == "https://www.google.com/search?q=python"


def test_read_this_page_is_the_page_summary() -> None:
    assert parsers._parse_browser_action("read this page").target == "summary|visible"


def test_default_browser_off_windows_is_chrome(monkeypatch) -> None:
    monkeypatch.undo()
    monkeypatch.setattr(keys.sys, "platform", "linux")
    assert keys.browser_process() == "chrome"
    assert keys.browser_label("msedge") == "Edge"


def test_show_my_downloads_stays_the_folder() -> None:
    assert keys.web_key("show downloads") is None
    assert keys.web_key("show my downloads") is None
    assert keys.web_key("browser downloads").keys == "ctrl+j"
