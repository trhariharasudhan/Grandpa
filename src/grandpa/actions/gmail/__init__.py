"""Safe modular Gmail integration for Grandpa."""

from grandpa.actions.gmail.auth import GmailAuthManager, GmailAuthStatus
from grandpa.actions.gmail.automation import GmailAutomation, handle_gmail_command
from grandpa.actions.gmail.client import GmailClient
from grandpa.actions.gmail.models import GmailAction, GmailMessageSummary, GmailResult
from grandpa.actions.gmail.parser import GmailParser
from grandpa.actions.gmail.safety import GmailSafetyPolicy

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
