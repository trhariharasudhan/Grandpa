"""Reply-ready notification (grandpa.frontend.app.notify)."""

from __future__ import annotations

import sys
import types

from grandpa.frontend.app import notify


def test_clip_keeps_text_short_and_on_one_line() -> None:
    assert notify._clip("a\n  b", 10) == "a b"
    assert notify._clip("x" * 50, 10).endswith("…")
    assert len(notify._clip("x" * 50, 10)) == 10


def test_toast_uses_winotify_with_grandpa_name(monkeypatch) -> None:
    shown: list[dict] = []

    class Fake:
        def __init__(self, **kw):
            shown.append(kw)

        def show(self):
            shown.append({"shown": True})

    monkeypatch.setattr(notify.sys, "platform", "win32")
    monkeypatch.setitem(
        sys.modules, "winotify", types.SimpleNamespace(Notification=Fake)
    )
    assert notify.show_toast("Python help", "Use items[::-1]") is True
    assert shown[0]["app_id"] == "Grandpa" and shown[0]["title"] == "Python help"
    assert shown[-1] == {"shown": True}


def test_nothing_happens_off_windows(monkeypatch) -> None:
    monkeypatch.setattr(notify.sys, "platform", "linux")
    assert notify.show_toast("t", "x") is False
    assert notify.flash_taskbar(123) is False


def test_reply_ready_without_a_window(monkeypatch) -> None:
    monkeypatch.setattr(notify, "show_toast", lambda title, text: True)
    assert notify.reply_ready(None, "", "") == {"toast": True, "flash": False}
