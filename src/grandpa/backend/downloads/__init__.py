"""Safe modular Downloads Manager for Grandpa."""

from grandpa.backend.downloads.automation import (
    DownloadsAutomation,
    handle_downloads_command,
)
from grandpa.backend.downloads.models import (
    DownloadAction,
    DownloadItem,
    DownloadResult,
)
from grandpa.backend.downloads.parser import DownloadsParser
from grandpa.backend.downloads.safety import DownloadsSafetyPolicy
from grandpa.backend.downloads.scanner import DownloadsScanner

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
