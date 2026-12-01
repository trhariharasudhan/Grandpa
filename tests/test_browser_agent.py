from __future__ import annotations

from grandpa.actions.browser.agent import (
    BrowserAgentStore,
    browser_agent_diagnostics,
    download_plan,
    fill_form_plan,
    plan_browser_workflow,
    search_web_plan,
)


def test_search_plan_is_low_risk(tmp_path, monkeypatch):
    monkeypatch.setenv("GRANDPA_BROWSER_AGENT_DB", str(tmp_path / "agent.db"))

    result = search_web_plan("Python tutorials")

    assert result["status"] == "planned"
    assert result["task"]["risk_level"] == "LOW"
    assert result["task"]["approval_required"] is False


def test_form_fill_and_download_require_approval(tmp_path, monkeypatch):
    monkeypatch.setenv("GRANDPA_BROWSER_AGENT_DB", str(tmp_path / "agent.db"))

    form = fill_form_plan("search", "FastAPI")
    download = download_plan("visible file")

    assert form["status"] == "requires_approval"
    assert form["task"]["approval_required"] is True
    assert download["status"] == "requires_approval"
    assert download["task"]["approval_required"] is True


def test_sensitive_browser_tasks_blocked(tmp_path, monkeypatch):
    monkeypatch.setenv("GRANDPA_BROWSER_AGENT_DB", str(tmp_path / "agent.db"))

    password = fill_form_plan("password", "secret")
    payment = plan_browser_workflow("fill payment card number")

    assert password["status"] == "blocked"
    assert password["task"]["risk_level"] == "BLOCKED"
    assert payment["status"] == "blocked"






def test_store_lists_tasks(tmp_path):
    store = BrowserAgentStore(tmp_path / "agent.db")
    plan_browser_workflow("show links on this page", store=store)

    assert store.count() == 1
    assert store.list()[0]["goal"] == "show links on this page"
    assert browser_agent_diagnostics(store=store)["task_count"] == 1
