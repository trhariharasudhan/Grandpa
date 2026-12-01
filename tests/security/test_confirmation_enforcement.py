"""Confirmation enforcement on the live CLI paths.

Covers docs/audit/FEATURE-INVENTORY.md findings 1, 6 and 7:

* ``Grandpa ask --tools shell_exec`` used to hardcode an always-approve
  callback (``cli/ask.py:413-414``), so a non-interactive invocation ran
  arbitrary shell commands with no prompt and no way to opt out.
* ``Grandpa agents ask`` defaulted ``--yes`` to ``True``
  (``cli/agent_cmd.py:642-644``), auto-approving the same tool set.
* Chat never handed a ``confirm_callback`` down to
  ``desktop_automation.execute_automation`` (``local_actions.py:1806``,
  ``chat_cmd.py:1886``), so the confirm-required tier at
  ``desktop_automation.py:37-45`` could never be satisfied.

The tests assert on the enforcement point, not on model behaviour: T1/T2
check whether a real shell command ran, T3 checks whether a
confirmation-gated tool executed, and T4/T5 assert on the callback
argument reaching ``execute_automation``.
"""

from __future__ import annotations

import inspect
from typing import Any
from unittest.mock import MagicMock

import pytest
from click.testing import CliRunner

from grandpa.actions.tools._stubs import BaseTool, ToolSpec
from grandpa.brain.agents._stubs import AgentContext, AgentResult, ToolUsingAgent
from grandpa.interface.cli import cli
from grandpa.platform.core.types import ToolCall, ToolResult

# Command the probe agent asks ``shell_exec`` to run. Set per-test so the
# marker path lands inside pytest's tmp_path.
_SHELL_COMMAND: dict[str, str] = {"command": "echo noop"}


# ---------------------------------------------------------------------------
# T1 / T2 helpers — `Grandpa ask --tools shell_exec`
# ---------------------------------------------------------------------------


class _ShellProbeAgent(ToolUsingAgent):
    """Agent that unconditionally issues one real ``shell_exec`` call.

    Stands in for the model's tool-calling decision so the test exercises
    the confirmation gate rather than a 0.5B model's reliability.
    """

    agent_id = "shell_probe_agent"

    def run(self, input, context: AgentContext | None = None, **kwargs):
        import json

        result = self._executor.execute(
            ToolCall(
                id="probe",
                name="shell_exec",
                arguments=json.dumps({"command": _SHELL_COMMAND["command"]}),
            )
        )
        return AgentResult(content=result.content, tool_results=[result], turns=1)


def _mock_engine() -> MagicMock:
    engine = MagicMock()
    engine.engine_id = "mock"
    engine.health.return_value = True
    engine.list_models.return_value = ["test-model"]
    engine.generate.return_value = {
        "content": "unused",
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        "model": "test-model",
        "finish_reason": "stop",
    }
    return engine




class TestAskShellExecConfirmation:
    """T1 / T2 — finding 1."""

    def test_t1_ask_does_not_run_shell_command_without_confirmation(
        self, ask_setup, tmp_path
    ) -> None:
        """Non-tty stdin and no --yes must NOT execute the shell command."""
        marker = tmp_path / "t1_marker.txt"
        _SHELL_COMMAND["command"] = f'echo ran > "{marker}"'

        result = CliRunner().invoke(
            cli,
            ["ask", "--agent", "shell_probe_agent", "--tools", "shell_exec", "go"],
        )

        assert not marker.exists(), (
            "shell_exec executed without confirmation on a non-tty stdin; "
            f"marker file was created. CLI output:\n{result.output}"
        )

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_t2_ask_runs_shell_command_with_explicit_yes(
        self, ask_setup, tmp_path
    ) -> None:
        """An explicit --yes must still execute the shell command."""
        marker = tmp_path / "t2_marker.txt"
        _SHELL_COMMAND["command"] = f'echo ran > "{marker}"'

        result = CliRunner().invoke(
            cli,
            [
                "ask",
                "--yes",
                "--agent",
                "shell_probe_agent",
                "--tools",
                "shell_exec",
                "go",
            ],
        )

        assert marker.exists(), (
            "shell_exec did not run even though --yes was passed. "
            f"CLI output:\n{result.output}"
        )


# ---------------------------------------------------------------------------
# T3 helpers — `Grandpa agents ask`
# ---------------------------------------------------------------------------


class _GatedTool(BaseTool):
    """Confirmation-gated tool that records whether it actually ran."""

    tool_id = "gated_probe"
    executed: list[str] = []

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="gated_probe",
            description="Confirmation-gated probe tool.",
            requires_confirmation=True,
        )

    def execute(self, **params: Any) -> ToolResult:
        _GatedTool.executed.append("ran")
        return ToolResult(tool_name="gated_probe", content="executed!", success=True)


class _FakeAgentExecutor:
    """Stand-in for AgentExecutor that mirrors its confirm propagation.

    Mirrors ``agents/executor.py:344-356``: the callback stored on the
    executor is forwarded into the agent's own ToolExecutor.
    """

    def execute_tick(self, agent_id: str) -> None:
        from grandpa.actions.tools._stubs import ToolExecutor

        kwargs: dict[str, Any] = {}
        callback = getattr(self, "_confirm_callback", None)
        if callback is not None:
            kwargs["interactive"] = True
            kwargs["confirm_callback"] = callback
        executor = ToolExecutor([_GatedTool()], **kwargs)
        executor.execute(ToolCall(id="1", name="gated_probe", arguments="{}"))


class _FakeManager:
    def send_message(self, *args, **kwargs) -> None:
        return None

    def list_messages(self, agent_id):
        return [{"direction": "agent_to_user", "content": "done"}]


class TestAgentsAskConfirmation:
    """T3 — finding 7."""



# ---------------------------------------------------------------------------
# T4 / T5 — chat's synthetic-input path
# ---------------------------------------------------------------------------


@pytest.fixture
def recorded_automation(monkeypatch):
    """Record the kwargs ``execute_automation`` is invoked with."""
    import grandpa.actions.local.execute
    from grandpa.actions.desktop.control.automation import AutomationResult

    calls: list[dict[str, Any]] = []

    def _fake_execute_automation(spec: str, **kwargs: Any):
        calls.append({"spec": spec, **kwargs})
        return AutomationResult(
            status="handled", action=spec, message="ok", tts_text="ok"
        )

    monkeypatch.setattr(
        grandpa.actions.local.execute, "execute_automation_spec", _fake_execute_automation
    )
    return calls


def _drive_chat_local_action(phrase: str, confirm) -> None:
    """Run the request/approve pair exactly as chat does.

    ``local_actions`` gates every ``kind="automation"`` result behind its
    own pending-approval store, so ``execute_automation`` is only reached
    on the follow-up "yes" turn. Chat passes the same callback on both.
    """
    from grandpa.actions.local import handle_local_action

    handle_local_action(phrase, confirm=confirm)
    handle_local_action("yes", confirm=confirm)


class TestChatSyntheticInputConfirmation:
    """T4 / T5 — finding 6."""

    def test_t4_chat_typing_asks_inline_and_a_no_types_nothing(
        self, monkeypatch, tmp_path
    ) -> None:
        """Rewritten when typing moved onto the action layer, not weakened.

        This used to assert that chat reached ``execute_automation`` with a
        non-None ``confirm_callback`` -- a check on the mechanism. Mapping
        ("automation", "type|") to ``keyboard_type`` moved chat's typing off that
        legacy path and onto the action layer, so the old assertion failed while
        the property it protected was intact: chat still has an inline callback,
        so ``run_parsed`` never reaches the deferred branch at all and asks in the
        same turn.

        Finding 6 was that chat could type without its confirmation tier being
        satisfied. That is what this now tests directly, in both directions,
        which is stronger than the call-site check it replaces: asking is only
        worth anything if a "no" stops the keystroke.
        """
        from tests.security.input_recorder import install

        monkeypatch.setenv("GRANDPA_LOCAL_ACTION_LOG", str(tmp_path / "actions.jsonl"))
        recorder = install(monkeypatch)
        asked: list[str] = []

        def refuse(plan, tier):
            asked.append(str(plan))
            return False

        _drive_chat_local_action("type hello", confirm=refuse)

        assert asked, "chat typed without asking anybody"
        assert [
            name for name in recorder.actuated if name.startswith("pyautogui.")
        ] == [], f"chat typed after its confirmation was refused: {recorder.calls}"

    @pytest.mark.real_actions(
        reason="drives the real AutomationControlService so an approved keystroke "
        "reaches an actuator; input_recorder replaced pyautogui, so it is recorded"
    )
    def test_t4b_chat_typing_on_a_yes_reaches_the_actuator(
        self, monkeypatch, tmp_path
    ) -> None:
        """The other direction, so the refusal above is not passing vacuously."""
        from tests.security.input_recorder import install

        monkeypatch.setenv("GRANDPA_LOCAL_ACTION_LOG", str(tmp_path / "actions.jsonl"))
        recorder = install(monkeypatch)
        asked: list[str] = []

        def approve(plan, tier):
            asked.append(str(plan))
            return True

        _drive_chat_local_action("type hello", confirm=approve)

        assert asked, "chat typed without asking anybody"
        assert [name for name in recorder.actuated if name.startswith("pyautogui.")], (
            f"an approved keystroke never reached an actuator: {recorder.calls}"
        )

    def test_t5_chat_press_passes_confirm_callback(self, recorded_automation) -> None:
        _drive_chat_local_action("press enter", confirm=lambda spec, perm: True)

        assert recorded_automation, "execute_automation was never reached"
        call = recorded_automation[-1]
        assert call["spec"] == "press|enter"
        assert call.get("confirm_callback") is not None, (
            "chat reached execute_automation with confirm_callback=None; "
            "the confirm-required tier can never be satisfied"
        )

    def test_t4b_chat_cmd_supplies_a_confirm_callback(self) -> None:
        """The chat REPL must actually pass ``confirm=`` at its call site."""
        from grandpa.interface.cli import chat_cmd

        source = inspect.getsource(chat_cmd)
        idx = source.find("local_action = handle_local_action(")
        assert idx != -1, "chat's handle_local_action call site moved"
        call_site = source[idx : idx + 200]
        assert "confirm=" in call_site, (
            "chat_cmd calls handle_local_action without a confirm callback, so "
            f"synthetic input can never be approved. Call site:\n{call_site}"
        )
