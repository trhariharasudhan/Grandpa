"""Terminal chat and the app only talk; the orb and character control the PC."""

from __future__ import annotations

from grandpa.backend.action_layer import interface_policy as policy
from grandpa.backend.action_layer.executor import execute
from grandpa.backend.action_layer.model import ActionRequest, Origin
from grandpa.backend.action_layer.tool_schema import (
    as_tool_definitions,
    core_tool_definitions,
)


def _names(defs) -> set[str]:
    return {d["function"]["name"] for d in defs}


def test_unset_means_full_control() -> None:
    assert policy.current() == policy.CONTROL
    assert policy.allowed("open_app") is True


def test_chat_front_end_refuses_pc_control(monkeypatch) -> None:
    monkeypatch.setenv(policy.ENV, "chat")
    result = execute(
        ActionRequest(
            action="open_app", parameters={"name": "notepad"}, origin=Origin.USER_CHAT
        )
    )
    assert result.error == policy.NOT_HERE
    assert "orb" in result.message


def test_chat_front_end_keeps_memory_notes_and_reminders(monkeypatch) -> None:
    monkeypatch.setenv(policy.ENV, "chat")
    for action in (
        "memory_recall",
        "notes_list",
        "reminder_list",
        "datetime_now",
        "web_search",
    ):
        assert policy.allowed(action), action
    for action in (
        "open_app",
        "file_delete",
        "browser_open",
        "mouse_click",
        "system_shutdown",
    ):
        assert not policy.allowed(action), action


def test_model_is_not_offered_pc_tools_in_chat(monkeypatch) -> None:
    monkeypatch.setenv(policy.ENV, "chat")
    names = _names(as_tool_definitions()) | _names(core_tool_definitions())
    assert "open_app" not in names and "file_delete" not in names
    assert "memory_recall" in names
    load = next(
        d for d in core_tool_definitions() if d["function"]["name"] == "load_tools"
    )
    domains = set(load["function"]["parameters"]["properties"]["domain"]["enum"])
    assert domains <= policy.CHAT_DOMAINS


def test_cli_sets_the_interface_per_command() -> None:
    import os

    from grandpa.frontend.cli import _set_interface

    _set_interface("app")
    assert os.environ[policy.ENV] == "chat"
    _set_interface("orb")
    assert os.environ[policy.ENV] == "control"
    _set_interface("doctor")
    assert os.environ[policy.ENV] == "control"


def test_chat_fast_path_points_pc_commands_to_the_orb(monkeypatch) -> None:
    """The local fast path must not open, plan or stage anything in chat."""
    from grandpa.backend.local import handle_local_action

    monkeypatch.setenv(policy.ENV, "chat")
    result = handle_local_action("open notepad")
    assert result.kind == "not_here" and "orb" in result.message
