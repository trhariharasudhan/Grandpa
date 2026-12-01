"""Safe modular Google Calendar integration for Grandpa."""

from grandpa.backend.calendar.auth import CalendarAuthManager, CalendarAuthStatus
from grandpa.backend.calendar.automation import (
    CalendarAutomation,
    handle_calendar_command,
)
from grandpa.backend.calendar.client import CalendarClient
from grandpa.backend.calendar.models import (
    CalendarAction,
    CalendarEventSummary,
    CalendarResult,
)
from grandpa.backend.calendar.parser import CalendarParser
from grandpa.backend.calendar.safety import CalendarSafetyPolicy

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
