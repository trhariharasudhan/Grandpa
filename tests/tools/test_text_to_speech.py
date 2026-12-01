"""Tests for the text_to_speech tool."""

from __future__ import annotations


def test_tts_tool_is_wired_into_the_builtin_loader():
    """The registry entry is only reachable in production via this list."""
    from grandpa.backend.tools import _BUILTINS

    assert "text_to_speech" in _BUILTINS




