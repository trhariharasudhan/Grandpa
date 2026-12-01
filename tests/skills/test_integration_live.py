"""Live integration tests for the skills system.

These tests require a running Ollama instance with qwen3.5:4b.
Mark: live
"""

from __future__ import annotations

import pytest

from grandpa.platform.core.events import EventBus, EventType
from grandpa.skills.runtime.manager import SkillManager


@pytest.mark.live
class TestSkillSystemIntegration:
    """Integration tests verifying skills flow end-to-end with a real engine."""


    def test_skill_catalog_in_system_prompt(self):
        """The skill catalog XML should be generated correctly."""
        bus = EventBus()
        mgr = SkillManager(bus=bus)
        from pathlib import Path

        mgr.discover(paths=[Path("~/.grandpa/skills/").expanduser()])

        catalog = mgr.get_catalog_xml()
        assert "<available_skills>" in catalog
        assert "research-and-summarize" in catalog
        assert "code-explainer" in catalog
        assert "math-solver" in catalog
        print(f"  Catalog XML:\n{catalog}")

    def test_skill_tool_invocation_returns_content(self):
        """Invoking a skill tool returns meaningful content."""
        bus = EventBus(record_history=True)
        mgr = SkillManager(bus=bus)
        from pathlib import Path

        mgr.discover(paths=[Path("~/.grandpa/skills/").expanduser()])

        # Test instruction-only skill
        tools = mgr.get_skill_tools()
        code_explainer = next(
            (t for t in tools if "code-explainer" in t.spec.name), None
        )
        assert code_explainer is not None, "code-explainer skill should exist"

        result = code_explainer.execute(task="explain a for loop")
        assert result.success
        assert (
            "programming language" in result.content.lower()
            or "plain language" in result.content.lower()
        ), f"Should return instructions, got: {result.content[:200]}"
        print(f"  code-explainer returned: {result.content[:200]}...")

        # Verify the bus is reachable (instruction-only skills don't run
        # a pipeline, so no SKILL_EXECUTE_* events here — tool-mode skills
        # emit them, covered in TestSkillEventsAndTracing below)
        assert bus.history is not None



@pytest.mark.live
class TestSkillEventsAndTracing:
    """Verify skills emit proper events for the Learning pipeline."""

    def test_skill_execution_emits_events(self):
        """Running a structured skill emits SKILL_EXECUTE_START/END events."""
        from grandpa.actions.tools._stubs import BaseTool, ToolExecutor, ToolSpec
        from grandpa.platform.core.types import ToolResult
        from grandpa.skills.runtime.executor import SkillExecutor
        from grandpa.skills.runtime.types import SkillManifest, SkillStep

        class EchoTool(BaseTool):
            tool_id = "echo"

            @property
            def spec(self):
                return ToolSpec(name="echo", description="Echo")

            def execute(self, **params):
                return ToolResult(
                    tool_name="echo",
                    content=params.get("text", "echoed"),
                    success=True,
                )

        bus = EventBus(record_history=True)
        te = ToolExecutor([EchoTool()])
        executor = SkillExecutor(te, bus=bus)

        manifest = SkillManifest(
            name="test_traced",
            steps=[
                SkillStep(
                    tool_name="echo",
                    arguments_template='{"text": "hello"}',
                    output_key="result",
                ),
            ],
        )
        result = executor.run(manifest)
        assert result.success

        events = [(e.event_type, e.data) for e in bus.history]
        event_types = [e[0] for e in events]
        assert EventType.SKILL_EXECUTE_START in event_types
        assert EventType.SKILL_EXECUTE_END in event_types

        # Verify event data
        start_event = next(e for e in events if e[0] == EventType.SKILL_EXECUTE_START)
        assert start_event[1]["skill"] == "test_traced"
        end_event = next(e for e in events if e[0] == EventType.SKILL_EXECUTE_END)
        assert end_event[1]["success"] is True
        print("  Events correctly emitted with skill metadata")
