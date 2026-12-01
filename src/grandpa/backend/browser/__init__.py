"""Browser domain package for Grandpa."""

from grandpa.backend.browser.agent import (
    BrowserAgentStore,
    analyze_browser_task,
    browser_agent_diagnostics,
    download_plan,
    extract_visible_buttons,
    extract_visible_links,
    fill_form_plan,
    get_browser_task,
    list_browser_tasks,
    plan_browser_workflow,
    search_web_plan,
    summarize_current_page,
)
from grandpa.backend.browser.automation import BrowserAutomation, handle_browser_command
from grandpa.backend.browser.executor import BrowserExecutor
from grandpa.backend.browser.models import BrowserAction, BrowserOperationResult
from grandpa.backend.browser.parser import BrowserParser

__all__ = [
    "BrowserAction",
    "BrowserAutomation",
    "BrowserExecutor",
    "BrowserOperationResult",
    "BrowserParser",
    "BrowserAgentStore",
    "analyze_browser_task",
    "browser_agent_diagnostics",
    "download_plan",
    "extract_visible_buttons",
    "extract_visible_links",
    "fill_form_plan",
    "get_browser_task",
    "list_browser_tasks",
    "plan_browser_workflow",
    "search_web_plan",
    "summarize_current_page",
    "handle_browser_command",
]
