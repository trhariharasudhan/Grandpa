"""Safe visible-screen automation built on Grandpa's existing services."""

from grandpa.actions.automation.models import (
    AutomationAction,
    AutomationResult,
    BoundingBox,
    LocatedElement,
    Point,
)
from grandpa.actions.automation.pipeline import (
    CommandExecutionResult,
    WindowsCommandPipeline,
)
from grandpa.actions.automation.planner import AutomationPlanner
from grandpa.actions.automation.service import (
    ScreenAutomationService,
    get_automation_service,
    handle_automation_command,
)

__all__ = [
    "AutomationAction",
    "AutomationPlanner",
    "AutomationResult",
    "BoundingBox",
    "CommandExecutionResult",
    "LocatedElement",
    "Point",
    "ScreenAutomationService",
    "WindowsCommandPipeline",
    "get_automation_service",
    "handle_automation_command",
]
