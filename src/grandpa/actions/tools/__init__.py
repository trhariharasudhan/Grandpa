"""Tool primitives with on-demand built-in registration."""

from __future__ import annotations

import importlib
import logging

from grandpa.actions.tools._stubs import BaseTool, ToolExecutor, ToolSpec

logger = logging.getLogger(__name__)
_BUILTINS = (
    "calculator",
    "think",
    "retrieval",
    "llm_tool",
    "file_read",
    "web_search",
    "code_interpreter",
    "repl",
    "storage_tools",
    "apply_patch",
)
_builtins_loaded = False


def load_builtin_tools() -> None:
    """Import tool implementations once to populate the tool registry."""
    global _builtins_loaded
    if _builtins_loaded:
        return
    for module in _BUILTINS:
        try:
            importlib.import_module(f"grandpa.actions.tools.{module}")
        except ImportError as exc:
            logger.debug("Optional tool %s unavailable: %s", module, exc)
    _builtins_loaded = True


__all__ = ["BaseTool", "ToolExecutor", "ToolSpec", "load_builtin_tools"]
