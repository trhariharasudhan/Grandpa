"""Safe local File Automation Engine for Grandpa."""

from grandpa.backend.files.automation import FileAutomation, handle_file_automation
from grandpa.backend.files.executor import FileExecutor
from grandpa.backend.files.models import FileAction, FileOperationResult
from grandpa.backend.files.parser import FileParser
from grandpa.backend.files.safety import FileSafetyPolicy

__all__ = [
    "FileAction",
    "FileAutomation",
    "FileExecutor",
    "FileOperationResult",
    "FileParser",
    "FileSafetyPolicy",
    "handle_file_automation",
]
