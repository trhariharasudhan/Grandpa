"""Safe local File Automation Engine for Grandpa."""

from grandpa.actions.files.automation import FileAutomation, handle_file_automation
from grandpa.actions.files.executor import FileExecutor
from grandpa.actions.files.models import FileAction, FileOperationResult
from grandpa.actions.files.parser import FileParser
from grandpa.actions.files.safety import FileSafetyPolicy

__all__ = [
    "FileAction",
    "FileAutomation",
    "FileExecutor",
    "FileOperationResult",
    "FileParser",
    "FileSafetyPolicy",
    "handle_file_automation",
]
