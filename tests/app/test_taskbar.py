"""Taskbar progress: a quiet no-op off Windows or without a window."""

from grandpa.frontend.app import taskbar


def test_off_windows_or_without_window_does_nothing(monkeypatch) -> None:
    monkeypatch.setattr(taskbar.sys, "platform", "linux")
    assert taskbar.set_busy(1234, True) is False
    monkeypatch.setattr(taskbar.sys, "platform", "win32")
    assert taskbar.set_busy(None, True) is False
    assert taskbar.set_busy(0, False) is False


def test_guid_parses_to_16_bytes() -> None:
    guid = taskbar._GUID.parse(taskbar._IID_ITASKBARLIST3)
    assert guid.Data1 == 0xEA1AFB91 and guid.Data2 == 0x9E28
