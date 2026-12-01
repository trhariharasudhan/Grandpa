"""Safe modular Downloads Manager for Grandpa."""

from grandpa.actions.downloads.automation import (
    DownloadsAutomation,
    handle_downloads_command,
)
from grandpa.actions.downloads.models import (
    DownloadAction,
    DownloadItem,
    DownloadResult,
)
from grandpa.actions.downloads.parser import DownloadsParser
from grandpa.actions.downloads.safety import DownloadsSafetyPolicy
from grandpa.actions.downloads.scanner import DownloadsScanner

__all__ = [
    "DownloadAction",
    "DownloadItem",
    "DownloadResult",
    "DownloadsAutomation",
    "DownloadsParser",
    "DownloadsSafetyPolicy",
    "DownloadsScanner",
    "handle_downloads_command",
]
