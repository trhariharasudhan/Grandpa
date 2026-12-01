"""Local Windows Application Manager."""

from grandpa.actions.apps.automation import ApplicationManager
from grandpa.actions.apps.inventory import (
    AppFindResult,
    AppInventoryRecord,
    find_app,
    list_apps,
    normalize_app_name,
    scan_app_inventory,
)

__all__ = [
    "AppFindResult",
    "AppInventoryRecord",
    "ApplicationManager",
    "find_app",
    "list_apps",
    "normalize_app_name",
    "scan_app_inventory",
]
