"""Ctrl+Alt+A runs `grandpa orb --toggle`: off when on, on when off."""

from __future__ import annotations

from click.testing import CliRunner

from grandpa.frontend.cli import avatar_cmd


def test_toggle_turns_a_running_orb_off_and_starts_nothing(monkeypatch):
    monkeypatch.setattr(avatar_cmd, "stop_running_orb", lambda: True)
    monkeypatch.setattr(
        avatar_cmd,
        "build",
        lambda **_k: (_ for _ in ()).throw(AssertionError("started")),
    )
    result = CliRunner().invoke(avatar_cmd.avatar, ["--toggle"])
    assert result.exit_code == 0
    assert "orb is off" in result.output


def test_nothing_running_means_nothing_to_stop(monkeypatch, tmp_path):
    monkeypatch.setenv("GRANDPA_HOME", str(tmp_path))
    monkeypatch.setattr("sys.platform", "linux")
    assert avatar_cmd.stop_running_orb(wait=0.1) is False


def test_key_turns_a_running_orb_off(monkeypatch):
    from grandpa.frontend.ui import orb_toggle, ring_native

    monkeypatch.setattr(ring_native, "ask_running_orb_to_quit", lambda: True)
    started = []
    monkeypatch.setattr(
        orb_toggle.subprocess, "Popen", lambda *a, **k: started.append(a)
    )
    assert orb_toggle.toggle() == "off"
    assert started == []


def test_key_starts_the_orb_when_none_is_running(monkeypatch, tmp_path):
    from grandpa.frontend.ui import orb_toggle, ring_native

    monkeypatch.setenv("GRANDPA_HOME", str(tmp_path))
    monkeypatch.setattr(ring_native, "ask_running_orb_to_quit", lambda: False)
    started = []
    monkeypatch.setattr(
        orb_toggle.subprocess, "Popen", lambda args, **k: started.append(args)
    )
    assert orb_toggle.toggle() == "on"
    assert started and started[0][-2:] == ["grandpa", "orb"]


def test_key_listener_presses_toggle(monkeypatch):
    from grandpa.frontend.ui import orb_hotkey, orb_toggle

    monkeypatch.setattr(orb_toggle, "toggle", lambda: "on")
    assert orb_hotkey.on_press() == "on"
    assert orb_hotkey.LABEL == "Ctrl+Alt+A"


def test_only_one_key_listener_runs(monkeypatch, tmp_path):
    from grandpa.frontend.ui import orb_hotkey

    monkeypatch.setenv("GRANDPA_HOME", str(tmp_path))
    assert orb_hotkey.claim_listener() is True


def test_key_pressed_while_the_orb_is_closing_waits_then_starts_a_new_one(
    monkeypatch, tmp_path
):
    """Off then on again quickly: the second press must not ask a closing orb to quit."""
    from grandpa.frontend.app import launch
    from grandpa.frontend.ui import orb_toggle, ring_native

    monkeypatch.setenv("GRANDPA_HOME", str(tmp_path))
    states = iter(["closing", "closing", "closing", "none"])
    monkeypatch.setattr(ring_native, "orb_window_state", lambda: next(states, "none"))
    monkeypatch.setattr(
        ring_native,
        "ask_running_orb_to_quit",
        lambda: (_ for _ in ()).throw(AssertionError("asked a closing orb to quit")),
    )
    monkeypatch.setattr(launch, "running_pid", lambda _name: None)
    monkeypatch.setattr("time.sleep", lambda _s: None)
    started = []
    monkeypatch.setattr(
        orb_toggle.subprocess, "Popen", lambda args, **k: started.append(args)
    )
    assert orb_toggle.toggle() == "on"
    assert started and started[0][-2:] == ["grandpa", "orb"]
