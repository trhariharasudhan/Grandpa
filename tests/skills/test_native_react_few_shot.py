"""Tests for native_react skill_few_shot_examples wiring (Plan 2B I3 fix)."""

from __future__ import annotations

from grandpa.brain.agents.native_react import REACT_SYSTEM_PROMPT, NativeReActAgent


class _StubEngine:
    def generate(self, *args, **kwargs):
        return {"content": "Final Answer: stub", "usage": {}}


class TestToolUsingAgentAcceptsKwarg:
    def test_default_empty_list(self):
        agent = NativeReActAgent(
            engine=_StubEngine(),
            model="stub",
            tools=[],
        )
        assert agent._skill_few_shot_examples == []

    def test_explicit_examples_stored(self):
        examples = ["### research-skill\nInput: q\nOutput: a"]
        agent = NativeReActAgent(
            engine=_StubEngine(),
            model="stub",
            tools=[],
            skill_few_shot_examples=examples,
        )
        assert agent._skill_few_shot_examples == examples

    def test_none_resolves_to_empty_list(self):
        agent = NativeReActAgent(
            engine=_StubEngine(),
            model="stub",
            tools=[],
            skill_few_shot_examples=None,
        )
        assert agent._skill_few_shot_examples == []


class TestReactSystemPromptPlaceholder:
    def test_format_with_empty_examples(self):
        rendered = REACT_SYSTEM_PROMPT.format(
            tool_descriptions="No tools available.",
            skill_examples="",
        )
        assert "## Skill Examples" not in rendered
        assert "No tools available." in rendered
        # ReAct format spec must still be present
        assert "Thought:" in rendered
        assert "Action:" in rendered
        assert "Final Answer:" in rendered

    def test_format_with_non_empty_examples(self):
        examples_block = (
            "## Skill Examples\n\n### research-skill\nInput: q\nOutput: a\n\n"
        )
        rendered = REACT_SYSTEM_PROMPT.format(
            tool_descriptions="No tools available.",
            skill_examples=examples_block,
        )
        assert "## Skill Examples" in rendered
        assert "research-skill" in rendered
        assert "Input: q" in rendered
        assert "Output: a" in rendered

