from __future__ import annotations

from grandpa.brain.agents.context import build_shared_context
from grandpa.brain.agents.registry import (
    agent_registry_diagnostics,
    list_agents,
    select_agents_for_goal,
)


def test_agent_registry_contains_expected_specialists():
    agents = {agent["agent_id"]: agent for agent in list_agents()}

    assert {
        "research_agent",
        "browser_agent",
        "desktop_agent",
        "memory_agent",
        "coding_agent",
    } <= set(agents)
    assert "mobile_agent" not in agents
    assert agents["browser_agent"]["capabilities"]
    assert agent_registry_diagnostics()["approval_bypass_allowed"] is False


def test_agent_selection_for_research_goal():
    selected = [
        agent.agent_id for agent in select_agents_for_goal("research Python tutorials")
    ]

    assert "memory_agent" in selected
    assert "research_agent" in selected
    assert "browser_agent" in selected


def test_shared_context_collects_local_observations(tmp_path, monkeypatch):
    monkeypatch.setenv("GRANDPA_PERSONAL_MEMORY_DB", str(tmp_path / "memory.db"))

    context = build_shared_context("analyze Grandpa health")

    assert context.task_id.startswith("mag_")
    assert context.planner_output["available"] is True
    assert "ranked_context" in context.memory_context
    assert "status" in context.browser_observations
    assert context.desktop_observations["available"] is True








