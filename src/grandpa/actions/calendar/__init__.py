"""Safe modular Google Calendar integration for Grandpa."""

from grandpa.actions.calendar.auth import CalendarAuthManager, CalendarAuthStatus
from grandpa.actions.calendar.automation import (
    CalendarAutomation,
    handle_calendar_command,
)
from grandpa.actions.calendar.client import CalendarClient
from grandpa.actions.calendar.models import (
    CalendarAction,
    CalendarEventSummary,
    CalendarResult,
)
from grandpa.actions.calendar.parser import CalendarParser
from grandpa.actions.calendar.safety import CalendarSafetyPolicy

__all__ = [
    "CalendarAction",
    "CalendarAuthManager",
    "CalendarAuthStatus",
    "CalendarAutomation",
    "CalendarClient",
    "CalendarEventSummary",
    "CalendarParser",
    "CalendarResult",
    "CalendarSafetyPolicy",
    "handle_calendar_command",
]
