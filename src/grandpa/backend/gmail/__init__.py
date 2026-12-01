"""Safe modular Gmail integration for Grandpa."""

from grandpa.backend.gmail.auth import GmailAuthManager, GmailAuthStatus
from grandpa.backend.gmail.automation import GmailAutomation, handle_gmail_command
from grandpa.backend.gmail.client import GmailClient
from grandpa.backend.gmail.models import GmailAction, GmailMessageSummary, GmailResult
from grandpa.backend.gmail.parser import GmailParser
from grandpa.backend.gmail.safety import GmailSafetyPolicy

__all__ = [
    "GmailAction",
    "GmailAuthManager",
    "GmailAuthStatus",
    "GmailAutomation",
    "GmailClient",
    "GmailMessageSummary",
    "GmailParser",
    "GmailResult",
    "GmailSafetyPolicy",
    "handle_gmail_command",
]
