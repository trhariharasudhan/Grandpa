"""Ctrl+Alt+G runs `grandpa orb --toggle`: off when on, on when off."""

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
