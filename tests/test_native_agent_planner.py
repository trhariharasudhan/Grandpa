from __future__ import annotations

from grandpa.actions.local import handle_local_action
from grandpa.brain.agents.runtime import list_agent_tasks, run_agent_goal
from grandpa.brain.planner import analyze_request, build_execution_plan, classify_goal
from grandpa.platform.mcp import execute_tool, list_tools


def test_planner_classifies_and_builds_execution_graph():
    analysis = analyze_request("research Python tutorials and summarize them")

    assert analysis.goal_class == "browser_research"
    assert analysis.workflow_suitable is True
    assert analysis.estimated_risk == "LOW"
    assert "browser.diagnostics" in analysis.required_skills
    assert analysis.graph.nodes[1].dependencies == ["step_1"] or analysis.graph.nodes[
        1
    ].dependencies == ("step_1",)

    graph = build_execution_plan("set up my coding workspace")
    assert graph.workflow_suitable is True
    assert graph.nodes


def test_planner_blocks_dangerous_goal():
    analysis = analyze_request("format my drive")

    assert classify_goal("format my drive") == "dangerous"
    assert analysis.estimated_risk == "BLOCKED"
    assert analysis.unsupported_reason


def test_mcp_bridge_lists_and_executes_runtime_tool(monkeypatch):
    def fake_desktop_action(payload):
        class Response:
            ok = True
            status = "completed"
            message = "Desktop summary ready."
            evidence = {"ready": True}
            action_id = None
            risk_level = "LOW"
            approval_required = False
            error = None

        return Response()

    # The desktop runtime skills reach the action layer now, not
    # pc_control, so the stand-in replaces the layer runner.
    monkeypatch.setattr(
        "grandpa.actions.desktop.layer_runner.run_through_the_layer", fake_desktop_action
    )
    tools = list_tools()
    assert any(tool["name"] == "desktop.summary" for tool in tools)

    result = execute_tool("desktop.summary")
    assert result["ok"] is True
    assert result["message"] == "Desktop summary ready."


def test_agent_runtime_creates_plan_task():
    task = run_agent_goal("organize my downloads folder", execute=False)

    assert task.status == "planned"
    assert task.analysis.workflow_suitable is True
    assert task.analysis.approval_needed_steps
    assert list_agent_tasks()


def test_local_action_routes_multi_step_goal_to_planner():
    result = handle_local_action("set up my coding workspace")

    assert result.status == "handled"
    assert result.kind == "agent_plan"
    assert "Agent plan" in result.message
    assert "desktop.summary" in result.message


