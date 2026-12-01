"""``Grandpa chat`` — interactive multi-turn chat REPL."""

from __future__ import annotations

import asyncio
import logging
import re
import sys
from pathlib import Path
from typing import Any, List, Optional

import click
from rich.console import Console
from rich.markdown import Markdown
from rich.text import Text

from grandpa.actions.action_layer.executor import execute as execute_action
from grandpa.brain.engine._base import (
    EngineConnectionError,
    EngineModelLoadError,
    EngineModelNotFoundError,
    EngineModelPullError,
)
from grandpa.brain.engine.messages import (
    engine_unavailable_message,
    log_generation_exception,
    model_load_failure_message,
    model_not_found_message,
    model_pull_guidance,
)
from grandpa.brain.response_cleanup import (
    GENERATION_ERROR_MESSAGE,
    clean_assistant_response,
    clean_error_message,
)
from grandpa.interface.cli._animation import TerminalAnimation
from grandpa.interface.cli._downloads_route import downloads_reply, downloads_status
from grandpa.interface.cli._downloads_route import (
    downloads_request as build_downloads_request,
)
from grandpa.interface.cli._google_route import (
    calendar_request as build_calendar_request,
)
from grandpa.interface.cli._google_route import gmail_request as build_gmail_request
from grandpa.interface.cli._google_route import google_reply, google_status
from grandpa.interface.cli._memory_route import (
    memory_reply,
    memory_status,
    memory_target,
)
from grandpa.interface.cli._memory_route import memory_request as build_memory_request
from grandpa.interface.cli._notes_route import notes_reply, notes_status
from grandpa.interface.cli._notes_route import notes_request as build_notes_request
from grandpa.interface.cli._reminders_route import reminder_reply, reminder_status
from grandpa.interface.cli._reminders_route import (
    reminder_request as build_reminder_request,
)
from grandpa.interface.cli._reminders_route import (
    routine_request as build_routine_request,
)
from grandpa.interface.cli._tool_names import resolve_tool_names
from grandpa.interface.cli._web_search_route import web_search_reply, web_search_status
from grandpa.interface.cli._web_search_route import (
    web_search_request as build_web_search_request,
)
from grandpa.interface.cli.input_ui import read_chat_input, select_from_list
from grandpa.interface.cli.slash_commands import (
    command_help_text,
    expand_namespaced_command,
    unknown_command_message,
)
from grandpa.interface.cli.theme import (
    CHAT_THEME,
    FAREWELL_TEXT,
    alternate_screen,
    help_commands_text,
    help_examples_text,
    help_modules_text,
    help_shortcuts_text,
    render_assistant_prefix,
    render_assistant_response,
    render_chat_home,
    render_help,
    render_status_message,
    render_user_message,
    resolve_display_name,
    user_prompt,
)
from grandpa.platform.core.config import consume_config_recovery_warnings, load_config
from grandpa.platform.core.consent import is_yes
from grandpa.platform.core.types import (
    CONVERSATION_WINDOW_MESSAGES,
    Conversation,
    Message,
    Role,
)

logger = logging.getLogger(__name__)

_THINKING_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")

NATURAL_MEMORY_LIST_INTENTS = {
    "show my memories",
    "list my memories",
    "show memories",
    "list memories",
}

NATURAL_MEMORY_ALL_INTENTS = {
    "show all memories",
    "list all memories",
}

NATURAL_MEMORY_RECALL_INTENTS = {
    "what do you remember",
    "what do you remember about me",
    "what do you know about me",
}

NATURAL_REMINDER_LIST_INTENTS = {
    "do i have any reminders",
    "list my reminders",
    "show me my reminders",
    "show my reminders",
    "what are my reminders",
    "what reminder do i have",
    "show reminders",
    "list reminders",
    "what reminders do i have",
}


def _read_input(prompt: str = "> ") -> Optional[str]:
    """Read user input with graceful EOF handling."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        return None


# Engine error wording lives in grandpa.brain.engine.messages now -- voice was
# importing these from chat, which is backwards. Kept as module-level aliases
# so chat's own call sites read the same.
_engine_unavailable_message = engine_unavailable_message
_model_not_found_message = model_not_found_message
_model_pull_guidance = model_pull_guidance
_log_generation_exception = log_generation_exception
_model_load_failure_message = model_load_failure_message


async def _stream_engine_response(
    engine: object,
    messages: List[Message],
    *,
    model: str,
    console: Console,
    thinking: "ThinkingAnimation",
) -> str:
    """Render one engine stream and return the assembled assistant response."""

    stream = getattr(engine, "stream")
    chunks: list[str] = []
    started = False
    try:
        async for raw_chunk in stream(messages, model=model):
            chunk = str(raw_chunk)
            if not chunk:
                continue
            if not started:
                thinking.stop()
                render_assistant_prefix(console)
                started = True
            chunks.append(chunk)
            console.print(Text(chunk), end="", markup=False, highlight=False)
    finally:
        thinking.stop()
        if started:
            console.print()
    return "".join(chunks)


class ThinkingAnimation(TerminalAnimation):
    """Small terminal-only spinner for blocking response generation."""

    frames = _THINKING_FRAMES
    thread_name = "grandpa-thinking-animation"

    def __init__(self, console: Console, *, interval: float = 0.1) -> None:
        super().__init__(console, interval=interval)
        self._enabled = bool(getattr(console, "is_terminal", False))


def _get_available_models(engine: Any = None) -> list[str]:
    """Retrieve available model identifiers from ModelRegistry and active engine runtime."""
    try:
        from grandpa.brain.intelligence.model_catalog import register_builtin_models
        from grandpa.platform.core.registry import ModelRegistry

        register_builtin_models()
        registered = [s.model_id for s in ModelRegistry.list_models()]
        if engine and hasattr(engine, "list_models"):
            try:
                for m in engine.list_models():
                    if m not in registered:
                        registered.append(m)
            except Exception:
                pass
        return registered
    except Exception:
        return []


def _get_ollama_models() -> list[str]:
    """Deprecated alias for _get_available_models."""
    return _get_available_models()


def _handle_memory_slash_command(command: str, *, store=None) -> str | None:
    if not command.startswith("/memory"):
        return None
    from grandpa.memory.memory_context import MemoryStore

    memory_store = store or MemoryStore()
    parts = command.split(maxsplit=2)
    if len(parts) == 1:
        return (
            "Memory commands:\n"
            "- /memory list\n"
            "- /memory all\n"
            "- /memory search <query>\n"
            "- /memory search <query> --all\n"
            "- /memory forget <query or id>\n"
            "You can also say: remember my name is Hari"
        )
    action = parts[1].lower()
    argument = parts[2].strip() if len(parts) > 2 else ""
    if action == "list":
        return _format_user_memories(memory_store.list_memories())
    if action == "all":
        return _format_memories(memory_store.list_memories())
    if action == "search":
        if not argument:
            return "Usage: /memory search <query>"
        include_internal = _strip_all_flag(argument)
        results = memory_store.search_memories(include_internal[0])
        results = _filter_memory_search_results(include_internal[0], results)
        if not include_internal[1]:
            results = _user_facing_memories(results)
        return _format_memories(results, heading="Matching memories:")
    if action == "forget":
        if not argument:
            return "Usage: /memory forget <query or id>"
        removed = memory_store.forget(argument)
        if removed:
            noun = "memory" if removed == 1 else "memories"
            return f"Forgot {removed} {noun}."
        return "No matching memory found."
    return "Unknown memory command. Try /memory for help."


def _handle_reminders_slash_command(command: str, *, store=None) -> str | None:
    if not command.startswith("/reminders"):
        return None
    from grandpa.actions.reminders import ReminderStore

    reminder_store = store or ReminderStore()
    parts = command.split(maxsplit=2)
    if len(parts) == 1:
        return (
            "Reminder commands:\n"
            "- /reminders list\n"
            "- /reminders all\n"
            "- /reminders cancel <id>\n"
            "You can also say: remind me in 30 minutes to drink water"
        )
    action = parts[1].lower()
    argument = parts[2].strip() if len(parts) > 2 else ""
    if action == "list":
        return _format_reminders(
            reminder_store.list(status="pending"), empty="No pending reminders found."
        )
    if action == "all":
        return _format_reminders(reminder_store.list(), empty="No reminders found.")
    if action == "cancel":
        if not argument:
            return "Usage: /reminders cancel <id>"
        reminder = reminder_store.cancel(argument)
        if reminder is None:
            return "Reminder not found."
        if reminder.status == "cancelled":
            return "Reminder cancelled."
        return f"Reminder is already {reminder.status}."
    return "Unknown reminder command. Try /reminders for help."


def _handle_files_slash_command(command: str) -> str | None:
    if not command.startswith("/files"):
        return None
    parts = command.split(maxsplit=2)
    if len(parts) == 1 or (len(parts) > 1 and parts[1].lower() == "help"):
        return (
            "File commands:\n"
            "- /files search <query>\n"
            "- /files recent\n"
            "- /files create-folder <name>\n"
            "- /files create-file <name>\n"
            "- /files rename <source> <destination>\n"
            "- /files copy <source> <destination>\n"
            "- /files move <source> <destination>\n"
            "- /files delete <path>\n"
            "- /files open <path>\n"
            "- /files zip <path>\n"
            "- /files extract <archive>\n"
            "- /files info <path>"
        )
    action = parts[1].lower()
    argument = parts[2].strip() if len(parts) > 2 else ""
    if action == "recent":
        from grandpa.actions.file_assistant import handle_file_command

        return handle_file_command("show recent files").message
    command_text = _files_slash_to_natural(action, argument)
    if command_text is None:
        return "Unknown file command. Try /files help."
    from grandpa.actions.file_assistant import handle_file_command

    return handle_file_command(command_text).message


def _files_slash_to_natural(action: str, argument: str) -> str | None:
    if action == "search" and argument:
        return f"find {argument}"
    if action == "create-folder" and argument:
        return f"create folder {argument}"
    if action == "create-file" and argument:
        return f"create file {argument}"
    if action in {"rename", "copy", "move"} and argument:
        parts = argument.split(maxsplit=1)
        if len(parts) != 2:
            return None
        return f"{action} {parts[0]} to {parts[1]}"
    if action == "delete" and argument:
        return f"delete {argument}"
    if action == "open" and argument:
        return f"open {argument}"
    if action == "zip" and argument:
        return f"zip {argument}"
    if action == "extract" and argument:
        return f"extract {argument}"
    if action == "info" and argument:
        return f"show properties of {argument}"
    return None


def _handle_browser_slash_command(command: str, *, confirm=None) -> str | None:
    if not command.startswith("/browser"):
        return None
    parts = command.split(maxsplit=3)
    if len(parts) == 1 or (len(parts) > 1 and parts[1].lower() == "help"):
        return (
            "Browser commands:\n"
            "- /browser open <url or site>\n"
            "- /browser search <query>\n"
            "- /browser search google <query>\n"
            "- /browser search youtube <query>\n"
            "- /browser search github <query>\n"
            "- /browser new-tab\n"
            "- /browser close-tab\n"
            "- /browser refresh\n"
            "- /browser back\n"
            "- /browser forward\n"
            "- /browser history\n"
            "- /browser downloads\n"
            "- /browser bookmarks\n"
            "- /browser current\n"
            "- /browser title\n"
            "- /browser url\n"
            "- /browser read\n"
            "- /browser summarize\n"
            "- /browser find <text>\n"
            "- /browser links\n"
            "- /browser tabs"
        )
    awareness_text = _browser_slash_to_awareness(command)
    if awareness_text is not None:
        from grandpa.actions.browser_awareness import handle_browser_awareness_command

        return handle_browser_awareness_command(awareness_text).message
    automation_text = _browser_slash_to_natural(command)
    if automation_text is None:
        return "Unknown browser command. Try /browser help."
    from grandpa.actions.browser import handle_browser_command

    return handle_browser_command(automation_text, confirm=confirm).message


def _browser_slash_to_awareness(command: str) -> str | None:
    parts = command.split(maxsplit=2)
    action = parts[1].lower() if len(parts) > 1 else ""
    mapping = {
        "current": "what page am i on",
        "title": "what is the title of this page",
        "url": "show the current url",
        "read": "read this page",
        "summarize": "summarize this page",
        "links": "list the links on this page",
        "tabs": "what tabs are open",
        "selected": "read selected text",
    }
    if action == "find" and len(parts) >= 3 and parts[2].strip():
        return f"find text {parts[2].strip()} on this page"
    return mapping.get(action)


def _browser_slash_to_natural(command: str) -> str | None:
    parts = command.split(maxsplit=3)
    action = parts[1].lower() if len(parts) > 1 else ""
    if action == "open" and len(parts) >= 3:
        return f"open {command.split(maxsplit=2)[2]}"
    if action == "search":
        if len(parts) == 3:
            return f"search google for {parts[2]}"
        if len(parts) >= 4 and parts[2].lower() in {
            "google",
            "youtube",
            "github",
            "stackoverflow",
            "stack-overflow",
        }:
            provider = (
                "stack overflow"
                if parts[2].lower() in {"stackoverflow", "stack-overflow"}
                else parts[2].lower()
            )
            return f"search {provider} for {parts[3]}"
        if len(parts) >= 3:
            return f"search google for {command.split(maxsplit=2)[2]}"
    mapping = {
        "new-tab": "open a new tab",
        "close-tab": "close current tab",
        "refresh": "refresh page",
        "back": "go back",
        "forward": "go forward",
        "history": "open browser history",
        "downloads": "open browser downloads",
        "bookmarks": "open browser bookmarks",
        "settings": "open browser settings",
    }
    return mapping.get(action)


def _handle_gmail_slash_command(command: str) -> str | None:
    if not command.startswith("/gmail"):
        return None
    parts = command.split(maxsplit=2)
    if len(parts) == 1 or (len(parts) > 1 and parts[1].lower() == "help"):
        return (
            "Gmail commands:\n"
            "- /gmail setup\n"
            "- /gmail status\n"
            "- /gmail inbox\n"
            "- /gmail unread\n"
            "- /gmail search <query>\n"
            "- /gmail read <selector>\n"
            "- /gmail summarize <selector>\n"
            "- /gmail labels\n"
            "- /gmail trash\n"
            "- /gmail archive"
        )
    command_text = _gmail_slash_to_natural(command)
    if command_text is None:
        return "Unknown Gmail command. Try /gmail help."
    from grandpa.actions.gmail import handle_gmail_command

    return handle_gmail_command(command_text).message


def _gmail_slash_to_natural(command: str) -> str | None:
    parts = command.split(maxsplit=2)
    action = parts[1].lower() if len(parts) > 1 else ""
    argument = parts[2].strip() if len(parts) > 2 else ""
    mapping = {
        "setup": "gmail setup",
        "status": "gmail status",
        "disconnect": "gmail disconnect",
        "inbox": "show inbox",
        "unread": "show unread emails",
        "labels": "show gmail labels",
        "trash": "move this email to trash",
        "archive": "archive this email",
        "send": "send the draft",
        "reply": "reply to this email",
        "forward": "forward this email",
    }
    if action == "search" and argument:
        return f"search gmail for {argument}"
    if action == "read":
        return (
            "read latest email"
            if not argument
            else f"read the latest email from {argument}"
        )
    if action == "summarize":
        return "summarize latest email" if not argument else f"summarize {argument}"
    if action == "draft" and argument:
        return f"draft an email to {argument}"
    return mapping.get(action)


def _handle_calendar_slash_command(command: str) -> str | None:
    if not command.startswith("/calendar"):
        return None
    parts = command.split(maxsplit=2)
    if len(parts) == 1 or (len(parts) > 1 and parts[1].lower() == "help"):
        return (
            "Calendar commands:\n"
            "- /calendar setup\n"
            "- /calendar status\n"
            "- /calendar today\n"
            "- /calendar tomorrow\n"
            "- /calendar week\n"
            "- /calendar upcoming\n"
            "- /calendar free\n"
            "- /calendar create <details>\n"
            "- /calendar update <details>\n"
            "- /calendar delete <details>"
        )
    command_text = _calendar_slash_to_natural(command)
    if command_text is None:
        return "Unknown Calendar command. Try /calendar help."
    from grandpa.actions.calendar import handle_calendar_command

    return handle_calendar_command(command_text).message


def _calendar_slash_to_natural(command: str) -> str | None:
    parts = command.split(maxsplit=2)
    action = parts[1].lower() if len(parts) > 1 else ""
    argument = parts[2].strip() if len(parts) > 2 else ""
    mapping = {
        "setup": "calendar setup",
        "status": "calendar status",
        "disconnect": "calendar disconnect",
        "today": "calendar today",
        "tomorrow": "calendar tomorrow",
        "week": "calendar week",
        "upcoming": "calendar upcoming",
        "free": "show free time",
    }
    if action == "free" and argument:
        return f"show free time {argument}"
    if action == "search" and argument:
        return f"search calendar for {argument}"
    if action == "create":
        return "create a meeting" if not argument else f"create a meeting {argument}"
    if action == "update":
        return "move my meeting" if not argument else f"move my meeting to {argument}"
    if action == "delete":
        return "cancel meeting" if not argument else f"cancel meeting {argument}"
    return mapping.get(action)


_NOTES_USAGE = {
    "search": "/notes search <query>",
    "open": "/notes open <name>",
    "create": "/notes create <name>",
    "append": "/notes append <name> <text>",
    "rename": "/notes rename <old> to <new>",
    "delete": "/notes delete <name>",
    "archive": "/notes archive <name>",
    "restore": "/notes restore <name>",
    "pin": "/notes pin <name>",
    "unpin": "/notes unpin <name>",
}


def _handle_notes_slash_command(command: str) -> str | None:
    if not command.startswith("/notes"):
        return None
    parts = command.split(maxsplit=2)
    if len(parts) == 1 or (len(parts) > 1 and parts[1].lower() == "help"):
        return (
            "Notes commands:\n"
            "- /notes list\n"
            "- /notes recent\n"
            "- /notes search <query>\n"
            "- /notes open <name>\n"
            "- /notes create <name>\n"
            "- /notes append <name> <text>\n"
            "- /notes rename <old> to <new>\n"
            "- /notes delete <name>\n"
            "- /notes archive <name>\n"
            "- /notes restore <name>\n"
            "- /notes pin <name>\n"
            "- /notes unpin <name>"
        )
    command_text = _notes_slash_to_natural(command)
    if command_text is None:
        usage = _NOTES_USAGE.get(parts[1].lower()) if len(parts) > 1 else None
        if usage is not None:
            return f"Which note? Use: {usage}"
        return "Unknown Notes command. Try /notes help."
    from grandpa.memory.notes import handle_notes_command

    return handle_notes_command(command_text).message


def _notes_slash_to_natural(command: str) -> str | None:
    parts = command.split(maxsplit=2)
    action = parts[1].lower() if len(parts) > 1 else ""
    argument = parts[2].strip() if len(parts) > 2 else ""
    mapping = {
        "list": "show my notes",
        "recent": "list recent notes",
    }
    if action == "search" and argument:
        return f"search notes for {argument}"
    if action == "open" and argument:
        return f"open my note {argument}"
    if action == "create" and argument:
        return f"create a note called {argument}"
    if action == "append" and argument:
        return f"notes append {argument}"
    if action == "rename" and argument:
        return f"rename note {argument}"
    if action in {"delete", "archive", "restore", "pin", "unpin"} and argument:
        return f"{action} note {argument}"
    return mapping.get(action)


def _handle_downloads_slash_command(command: str) -> str | None:
    if not command.startswith("/downloads"):
        return None
    parts = command.split(maxsplit=2)
    if len(parts) == 1 or (len(parts) > 1 and parts[1].lower() == "help"):
        return (
            "Downloads commands:\n"
            "- /downloads recent\n"
            "- /downloads today\n"
            "- /downloads latest\n"
            "- /downloads search <query>\n"
            "- /downloads large\n"
            "- /downloads incomplete\n"
            "- /downloads organize\n"
            "- /downloads move <selector> <destination>\n"
            "- /downloads archive <selector>\n"
            "- /downloads delete <selector>\n"
            "- /downloads duplicates\n"
            "- /downloads info <selector>"
        )
    command_text = _downloads_slash_to_natural(command)
    if command_text is None:
        return "Unknown Downloads command. Try /downloads help."
    from grandpa.actions.downloads import handle_downloads_command

    return handle_downloads_command(command_text).message


def _downloads_slash_to_natural(command: str) -> str | None:
    parts = command.split(maxsplit=2)
    action = parts[1].lower() if len(parts) > 1 else ""
    argument = parts[2].strip() if len(parts) > 2 else ""
    mapping = {
        "recent": "show recent downloads",
        "today": "show downloads from today",
        "latest": "open latest download",
        "large": "show large downloads",
        "incomplete": "show incomplete downloads",
        "organize": "organize my downloads folder",
        "duplicates": "show duplicate downloads",
    }
    if action == "search" and argument:
        return f"find downloaded {argument}"
    if action == "info" and argument:
        return f"downloads info {argument}"
    if action == "archive" and argument:
        return f"downloads archive {argument}"
    if action == "delete" and argument:
        return f"downloads delete {argument}"
    if action == "move" and argument:
        return f"downloads move {argument}"
    return mapping.get(action)


def _handle_search_slash_command(command: str) -> str | None:
    if not command.startswith("/search"):
        return None
    parts = command.split(maxsplit=2)
    if len(parts) == 1 or (len(parts) > 1 and parts[1].lower() == "help"):
        return (
            "Search commands:\n"
            "- /search web <query>\n"
            "- /search news <query>\n"
            "- /search official <query>\n"
            "- /search recent <query>\n"
            "- /search sources\n"
            "- /search clear-cache"
        )
    command_text = _search_slash_to_natural(command)
    if command_text is None:
        return "Unknown Search command. Try /search help."
    from grandpa.actions.web_search import handle_web_search_command

    return handle_web_search_command(command_text).message


def _search_slash_to_natural(command: str) -> str | None:
    parts = command.split(maxsplit=2)
    action = parts[1].lower() if len(parts) > 1 else ""
    argument = parts[2].strip() if len(parts) > 2 else ""
    if action == "web" and argument:
        return f"search the web for {argument}"
    if action == "news" and argument:
        return f"search news for {argument}"
    if action == "official" and argument:
        return f"search official docs for {argument}"
    if action == "recent" and argument:
        return f"find recent articles from the last week about {argument}"
    if action == "sources":
        return "show sources"
    if action == "clear-cache":
        return "clear web search cache"
    return None


def _handle_apps_slash_command(command: str) -> str | None:
    if not command.startswith("/apps"):
        return None
    parts = command.split(maxsplit=2)
    if len(parts) == 1 or (len(parts) > 1 and parts[1].lower() == "help"):
        return (
            "Application commands:\n"
            "- /apps scan\n"
            "- /apps refresh\n"
            "- /apps list\n"
            "- /apps search <name>\n"
            "- /apps find <name>\n"
            "- /apps running\n"
            "- /apps open <name>"
        )
    action = parts[1].lower()
    argument = parts[2].strip() if len(parts) > 2 else ""
    from grandpa.actions.desktop.automation import handle_desktop_command

    if action in {"scan", "refresh"}:
        return handle_desktop_command("refresh application database").message
    if action == "list":
        return handle_desktop_command("list installed applications").message
    if action == "running":
        return handle_desktop_command("what apps are running").message
    if action in {"search", "find"} and argument:
        return handle_desktop_command(f"search applications for {argument}").message
    if action == "open" and argument:
        return handle_desktop_command(f"open {argument}").message
    return "Unknown applications command. Try /apps help."


def _handle_module_slash_command(command: str) -> str | None:
    command_name = command.split(maxsplit=1)[0].lower()
    return command_help_text(command_name)


def _handle_help_slash_command(command: str) -> str | None:
    parts = command.lower().split(maxsplit=1)
    if parts[0] != "/help":
        return None
    if len(parts) == 1:
        return None
    topic = parts[1].strip()
    if topic == "commands":
        return help_commands_text("commands")
    if topic == "examples":
        return help_examples_text()
    if topic == "modules":
        return help_modules_text()
    if topic == "shortcuts":
        return help_shortcuts_text()
    if topic in {"all", "tools", "advanced"}:
        return help_commands_text(topic)
    return (
        "Unknown help topic. Try /help commands, /help tools, /help advanced, "
        "/help all, /help examples, /help modules, or /help shortcuts."
    )


def _unknown_slash_command_message(command: str) -> str:
    return unknown_command_message(command)


SEARCH_ANSWER_PROMPT = (
    "Answer the user's question in one or two short sentences, using only the "
    "search results below. Results can disagree or be out of date: prefer the "
    "most recent information and say plainly if they conflict. No lists, no "
    "links, no 'according to the search results'."
)


def _answer_from_search(engine, model, question: str, result):
    """A short answer from the search results, then the sources.

    "Who is the CM of Tamil Nadu?" came back as a pasted page of snippets
    that named two different people (an old Q&A site and this year's news).
    The results are read once more by the model for a one-sentence answer;
    the sources stay underneath so it can be checked. If the model is not
    available the raw results are shown, as before.
    """
    import dataclasses

    raw = str(result.message or "")
    sources = ""
    parts = re.split(r"(?im)^\s*sources?\s*:\s*$", raw, maxsplit=1)
    if len(parts) == 2:
        sources = "Sources:" + parts[1]
    try:
        reply = engine.generate(
            [
                Message(role=Role.SYSTEM, content=SEARCH_ANSWER_PROMPT),
                Message(role=Role.USER, content=f"Question: {question}\n\nSearch results:\n{parts[0]}"),
            ],
            model=model,
        )
        answer = (reply.get("content", "") if isinstance(reply, dict) else str(reply)).strip()
    except Exception:  # noqa: BLE001 - the raw results are still an answer
        logger.debug("search answer could not be written", exc_info=True)
        return result
    if not answer:
        return result
    message = answer + ("\n\n" + sources.strip() if sources else "")
    try:
        return dataclasses.replace(result, message=message)
    except TypeError:
        return result


#: The yes/no question for actions whose name alone was the question.
_PLAIN_QUESTIONS = {
    "system_lock": "Lock your PC now?",
    "system_sleep": "Put your PC to sleep now?",
    "system_restart": "Restart your PC now? Unsaved work in open apps may be lost.",
    "system_shutdown": "Shut down your PC now? Unsaved work in open apps may be lost.",
    "empty_recycle_bin": "Empty the Recycle Bin? Those files cannot be brought back.",
}

#: Asked as a plain yes/no in chat and run on yes (the action layer's route),
#: never staged behind an approval code a voice user cannot answer.
_ASK_YES_NO_ACTIONS = frozenset(
    {
        "system_lock",
        "system_sleep",
        "system_restart",
        "system_shutdown",
        "empty_recycle_bin",
        # "Close, completed." (misheard "close calculator") reached the old
        # approval-code path and the "yes" that followed found nothing pending.
        "close_app",
    }
)


def _desktop_action_confirmer(browser_confirm, *, user_said_it: bool = False):
    """Adapt chat's (prompt, tier) callback to the desktop handler's (action).

    This one callback answers every question the desktop handler asks: a
    browser launch, but also shut down, restart, sleep and emptying the
    Recycle Bin. ``user_said_it`` may skip the question for the browser launch
    only ("open Chrome" in the user's own words); every other action is asked.
    """
    if browser_confirm is None:
        return None

    def _confirm(action) -> bool:
        from grandpa.actions.desktop.automation import _is_browser_launch

        if _is_browser_launch(action):
            if user_said_it:
                return True
            return browser_confirm(f"open {action.label}", "requires_confirmation")
        return browser_confirm(f"{action.label}?", "requires_confirmation")

    return _confirm


def _recent_exchanges(history: list[Message]) -> list[Message]:
    """The prior turns an agent should see, newest-last.

    Two things are dropped. The system message, because
    ``BaseAgent._build_messages`` supplies its own and a second one would
    either duplicate it or silently suppress it. And the final user message,
    because that is this turn's input and the agent appends it itself --
    passing it here would send it twice.

    Capped at :data:`CONVERSATION_WINDOW_MESSAGES`, which carries the reasoning
    for the number.
    """
    prior = [message for message in history if message.role != Role.SYSTEM]
    if prior and prior[-1].role == Role.USER:
        prior = prior[:-1]
    return prior[-CONVERSATION_WINDOW_MESSAGES:]


def _handle_natural_assistant_intent(
    text: str,
    *,
    memory_store=None,
    reminder_store=None,
    spoken: bool = False,
    automation_service=None,
    browser_confirm=None,
    user_said_it: bool = False,
) -> str | None:
    """``user_said_it``: the text is the user's own request, so opening the
    browser or a search page needs no second yes (grandpa.platform.core.risk_policy).
    Every other question is still asked through ``browser_confirm``."""
    from grandpa.brain.planner.routing import handle_executive_goal

    planned = handle_executive_goal(
        text,
        automation_service=automation_service,
        source="voice" if spoken else "chat",
    )
    if planned is not None:
        return planned
    from grandpa.actions.browser import handle_browser_command

    # Browser shortcuts are keyboard input. Voice cannot consent to that, so
    # spoken turns get a runner that refuses rather than one that presses.
    from grandpa.actions.browser.executor import refuse_hotkey

    navigate_confirm = browser_confirm
    if user_said_it and browser_confirm is not None:

        def navigate_confirm(prompt: str, permission: str) -> bool:
            # a page the user named in their own words: no second yes
            return True

    browser_result = handle_browser_command(
        text,
        confirm=navigate_confirm,
        hotkey_runner=refuse_hotkey if spoken else None,
    )
    if not browser_result.should_fallback:
        return browser_result.message
    from grandpa.actions.automation import WindowsCommandPipeline

    pipeline_result = WindowsCommandPipeline(
        automation_service=automation_service,
        source="chat",
        confirm=_desktop_action_confirmer(browser_confirm, user_said_it=user_said_it),
    ).handle(text, spoken=spoken)
    if not pipeline_result.should_fallback:
        return pipeline_result.message
    from grandpa.actions.projects import handle_project_command

    project_result = handle_project_command(text)
    if not project_result.should_fallback:
        return project_result.message
    memory_message = _handle_natural_memory_intent(text, store=memory_store)
    if memory_message is not None:
        return memory_message
    return _handle_natural_reminder_intent(text, store=reminder_store)


def _handle_natural_memory_intent(text: str, *, store=None) -> str | None:
    normalized = _normalize_local_intent(text)
    if normalized in NATURAL_MEMORY_ALL_INTENTS:
        from grandpa.memory.memory_context import MemoryStore

        memory_store = store or MemoryStore()
        return _format_memories(memory_store.list_memories())
    if normalized in NATURAL_MEMORY_LIST_INTENTS:
        from grandpa.memory.memory_context import MemoryStore

        memory_store = store or MemoryStore()
        return _format_user_memories(memory_store.list_memories())

    from grandpa.memory.core.intent import MemoryIntent
    from grandpa.memory.core.service import MemoryService

    svc = MemoryService.get_instance()
    route = svc.parse_and_route_intent(text)
    if route is None:
        return None

    if route.intent == MemoryIntent.DO_NOT_REMEMBER:
        svc.set_session_memory_enabled(False)
        return "Memory retrieval has been disabled for this session."

    if route.intent == MemoryIntent.SESSION_CONTROL:
        if route.action_type == "enable_session_memory":
            svc.set_session_memory_enabled(True)
            return "Memory retrieval has been enabled for this session."
        if route.action_type == "disable_session_memory":
            svc.set_session_memory_enabled(False)
            return "Memory retrieval has been disabled for this session."

    if route.intent == MemoryIntent.CLEAR:
        if route.scope == "session":
            svc.short_term.clear()
            return "Cleared short-term session memory."

    if route.intent == MemoryIntent.REMEMBER:
        if (
            route.action_type == "save_preference"
            and route.target_key
            and route.target_value
        ):
            svc.remember_preference(route.target_key, route.target_value)
            return f"Saved preference: {route.target_key} = {route.target_value}"
        if route.action_type == "save_project_info" and route.target_value:
            svc.remember_project_result(
                project_name=route.project_name or "Grandpa",
                goal="Set project information",
                status="completed",
                project_path=route.target_value
                if _looks_like_a_path(route.target_value)
                else str(Path.cwd()),  # noqa: E501
            )
            return f"Saved project memory for {route.project_name or 'Grandpa'}."
        if route.action_type == "save_knowledge":
            # Plain "remember that ..." facts belong in the personal memory store
            # that chat recalls from and injects as context. Leave them to
            # memory_context.handle_memory_command later in the chain.
            return None
        if route.target_value:
            item = svc.remember_explicit(
                text=route.target_value,
                category=route.scope
                if route.scope in ("knowledge", "project", "session", "preference")
                else "knowledge",
            )
            return f"I will remember that: {item.content}"

    if route.intent == MemoryIntent.RECALL:
        if route.action_type == "recall_preference" and route.target_key:
            val = svc.preferences.get_preference(route.target_key)
            if val:
                return f"Your {route.target_key.replace('pref_', '').replace('_', ' ')} is {val}."
            return f"I do not have a recorded preference for {route.target_key}."
        if route.action_type == "recall_latest_feature":
            proj = svc.projects.get_project_summary(route.project_name or "Grandpa")
            if proj and proj.metadata.get("latest_feature"):
                return f"The last completed feature for {route.project_name or 'Grandpa'} was {proj.metadata['latest_feature']}."
            return f"No completed feature history found for {route.project_name or 'Grandpa'}."
        if route.action_type == "recall_latest_commit":
            proj = svc.projects.get_project_summary(route.project_name or "Grandpa")
            if proj and proj.metadata.get("latest_commit"):
                return f"The latest recorded commit for {route.project_name or 'Grandpa'} is {proj.metadata['latest_commit']}."
            return f"No commit history recorded for {route.project_name or 'Grandpa'}."
        if route.action_type == "recall_last_failed_plan":
            proj = svc.projects.get_project_summary(route.project_name or "Grandpa")
            if proj and proj.metadata.get("last_failed_plan"):
                return f"The last failed plan for {route.project_name or 'Grandpa'} was: {proj.metadata['last_failed_plan']}."
            return f"No failed plan history recorded for {route.project_name or 'Grandpa'}."

    if route.intent == MemoryIntent.FORGET:
        if route.scope == "preference" and route.target_key:
            svc.preferences.delete_preference(route.target_key)
            return f"Forgot preference: {route.target_key}."
        if route.target_key:
            svc.forget(route.target_key)
            return f"Forgot memory for {route.target_key}."

    if route.intent == MemoryIntent.SHOW:
        if route.action_type == "show_preferences":
            prefs = svc.preferences.list_all_preferences()
            lines = ["Saved preferences:"]
            for k, v in prefs.items():
                lines.append(f"- {k}: {v}")
            return "\n".join(lines)
        if route.action_type == "show_project_status":
            proj = svc.projects.get_project_summary(route.project_name or "Grandpa")
            if proj:
                return f"Project {proj.project_name or 'Grandpa'}: {proj.content}"
            return f"No project memory found for {route.project_name or 'Grandpa'}."

    if route.intent == MemoryIntent.RESUME:
        proj_name = route.project_name or "Grandpa"
        items = svc.list_memories(category="project", project_name=proj_name, limit=100)

        path_val = str(Path.cwd())
        feature_val = "N/A"
        commit_val = "N/A"
        next_task_val = "N/A"

        for item in items:
            k = item.key.lower()
            content = item.content
            meta = item.metadata or {}
            if meta.get("project_path"):
                path_val = meta["project_path"]
            if meta.get("latest_feature"):
                feature_val = meta["latest_feature"]
            if meta.get("latest_commit"):
                commit_val = meta["latest_commit"]
            if meta.get("next_task"):
                next_task_val = meta["next_task"]

            if (
                k == "project_path"
                or k.endswith("_path")
                or k.endswith("_project_path")
            ):
                path_val = content
            elif (
                k == "latest_feature"
                or k.endswith("_latest_feature")
                or k.endswith("_feature")
            ):
                feature_val = content
            elif (
                k == "latest_commit"
                or k.endswith("_latest_commit")
                or k.endswith("_commit")
            ):
                commit_val = content
            elif k == "next_task" or k.endswith("_next_task"):
                next_task_val = content

        parts = [f"Resuming {proj_name} project.", f"Path: {path_val}."]
        if feature_val != "N/A":
            parts.append(f"Latest Feature: {feature_val}.")
        if commit_val != "N/A":
            parts.append(f"Latest Commit: {commit_val}.")
        if next_task_val != "N/A":
            parts.append(f"Next Task: {next_task_val}.")

        return " ".join(parts)

    return None


def _handle_natural_reminder_intent(text: str, *, store=None) -> str | None:
    normalized = _normalize_local_intent(text)
    if _is_natural_reminder_list_intent(normalized):
        from grandpa.actions.reminders import ReminderStore

        reminder_store = store or ReminderStore()
        return _format_reminders(
            reminder_store.list(status="pending"),
            empty=(
                "No pending reminders found. You can create one with: "
                "remind me in 30 minutes to drink water"
            ),
        )
    cancel_match = re.match(r"^(cancel|delete|remove)\s+reminder\s+(.+)$", normalized)
    if cancel_match:
        from grandpa.actions.reminders import ReminderStore

        reminder_store = store or ReminderStore()
        reminder_id = cancel_match.group(2).strip()
        reminder = reminder_store.cancel(reminder_id)
        if reminder is None:
            return "Reminder not found. Use /reminders list to see reminder IDs."
        if reminder.status == "cancelled":
            return "Reminder cancelled."
        return f"Reminder is already {reminder.status}."
    return None


def _is_natural_reminder_list_intent(normalized: str) -> bool:
    if normalized in NATURAL_REMINDER_LIST_INTENTS:
        return True
    return bool(
        re.fullmatch(r"(show|list)\s+(me\s+)?(my\s+)?reminders", normalized)
        or re.fullmatch(r"what\s+reminders?\s+do\s+i\s+have", normalized)
        or re.fullmatch(r"what\s+are\s+my\s+reminders", normalized)
        or re.fullmatch(r"do\s+i\s+have\s+any\s+reminders", normalized)
    )


def _format_memories(items: list[dict], *, heading: str = "Saved memories:") -> str:
    if not items:
        return "No memories found."
    lines = [heading]
    for item in items[:20]:
        lines.append(
            f"- #{item['id']} {item['category']}/{item['key']}: {item['value']}"
        )
    return "\n".join(lines)


def _format_user_memories(items: list[dict]) -> str:
    visible = _user_facing_memories(items)
    if not visible:
        return (
            "No user-facing memories found.\n"
            "Use /memory all to show internal memories.\n"
            "You can save one with: remember my name is Hari"
        )
    grouped: dict[str, list[dict]] = {
        "Personal": [],
        "Projects": [],
        "Tools & Preferences": [],
        "Other": [],
    }
    for item in visible[:15]:
        grouped[_memory_group(item)].append(item)
    lines = ["Saved memories:"]
    for heading, group_items in grouped.items():
        if not group_items:
            continue
        lines.append("")
        lines.append(heading)
        for item in group_items:
            lines.append(f"- {_friendly_memory_line(item)}")
    lines.append("")
    lines.append("Use /memory all to show internal memories.")
    return "\n".join(lines)


def _user_facing_memories(items: list[dict]) -> list[dict]:
    visible = [item for item in items if _is_user_facing_memory(item)]
    deduped: list[dict] = []
    seen: set[str] = set()
    for item in visible:
        fingerprint = _memory_fingerprint(item)
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        deduped.append(item)
    return deduped


def _filter_memory_search_results(query: str, items: list[dict]) -> list[dict]:
    query_terms = _memory_search_terms(query)
    if not query_terms:
        return []
    return [item for item in items if _memory_matches_query_terms(item, query_terms)]


def _memory_matches_query_terms(item: dict, query_terms: list[str]) -> bool:
    candidate = _normalize_memory_text(
        " ".join(
            str(item.get(field) or "")
            for field in ("category", "key", "value", "source")
        )
    )
    if not candidate:
        return False
    phrase = " ".join(query_terms)
    if len(query_terms) > 1 and phrase in candidate:
        return True
    candidate_terms = set(candidate.split())
    return all(term in candidate_terms for term in query_terms)


def _memory_search_terms(query: str) -> list[str]:
    return _normalize_memory_text(query).split()


def _is_user_facing_memory(item: dict) -> bool:
    category = str(item.get("category") or "").lower()
    key = str(item.get("key") or "").lower()
    source = str(item.get("source") or "").lower()
    value = str(item.get("value") or "").lower()
    internal_haystack = f"{category} {key} {value} {source}"
    if category in {"work_context", "diagnostics"}:
        return False
    internal_markers = (
        "agent_goal",
        "burn_in",
        "burn in",
        "diagnostics",
        "multi_agent",
        "diagnostic",
        "readiness",
        "browser",
        "planner",
        "generated",
        "test marker",
        "validation marker",
        "work_context",
    )
    return not any(marker in internal_haystack for marker in internal_markers)


def _memory_fingerprint(item: dict) -> str:
    value = _normalize_memory_text(str(item.get("value") or ""))
    if value:
        return f"{_memory_group(item)}:{value}"
    return f"{_memory_group(item)}:{_normalize_memory_text(str(item.get('key') or ''))}"


def _normalize_memory_text(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def _memory_group(item: dict) -> str:
    category = str(item.get("category") or "")
    key = str(item.get("key") or "")
    key_lower = key.lower()
    if category == "project" or "project" in key:
        return "Projects"
    if (
        category in {"preferences", "apps_tools"}
        or key_lower.startswith("uses")
        or key_lower.startswith("preferred")
    ):
        return "Tools & Preferences"
    if category == "people" or key in {"name", "my_name"}:
        return "Personal"
    return "Other"


def _friendly_memory_line(item: dict) -> str:
    key = str(item.get("key") or "").replace("_", " ")
    value = str(item.get("value") or "")
    if key:
        return f"{key}: {value}"
    return value


def _strip_all_flag(argument: str) -> tuple[str, bool]:
    parts = argument.split()
    filtered = [part for part in parts if part != "--all"]
    return " ".join(filtered).strip(), len(filtered) != len(parts)


def _format_reminders(items: list, *, empty: str) -> str:
    from grandpa.actions.reminders import friendly_time

    if not items:
        return empty
    lines = ["Reminders:"]
    for reminder in items[:20]:
        lines.append(
            f"- {reminder.message}, {friendly_time(reminder.due_at)} "
            f"({reminder.status}, id {reminder.id})"
        )
    return "\n".join(lines)


def _normalize_local_intent(text: str) -> str:
    return " ".join(text.lower().strip(" ?!.").split())


def _looks_like_a_path(value: str) -> bool:
    """Did the user hand us a filesystem path, rather than a project's name?

    This read ``"d:\\" in value.lower()`` -- true only for one developer's
    drive, so a path on any other was treated as a name and thrown away.
    """
    text = (value or "").strip()
    if not text:
        return False
    return bool(re.match(r"^[a-zA-Z]:[\\/]", text)) or text.startswith(("/", "~", "."))


def _open_fullscreen_interface(ctx: click.Context, fullscreen: bool | None) -> bool:
    """A person typed `grandpa chat` at a real terminal, with no screen flag."""
    import os

    if fullscreen is not None or (ctx.obj and ctx.obj.get("fullscreen") is not None):
        return False
    if os.environ.get("GRANDPA_NO_TUI", "") in {"1", "true"} or os.environ.get(
        "GRANDPA_TESTING"
    ):
        return False
    from grandpa.interface.tui.app import can_run_fullscreen

    return can_run_fullscreen()


@click.command()
@click.option("-e", "--engine", "engine_key", default=None, help="Engine backend.")
@click.option("-m", "--model", "model_name", default=None, help="Model to use.")
@click.option("-a", "--agent", "agent_name", default=None, help="Agent type.")
@click.option("--tools", default=None, help="Comma-separated tool names.")
@click.option("--system", "system_prompt", default=None, help="Custom system prompt.")
@click.option("--tui", "tui_mode", is_flag=True, default=True, hidden=True)
@click.option(
    "--fullscreen/--no-fullscreen",
    "fullscreen",
    default=None,
    help="Run chat in full-screen alternate terminal buffer.",
)
@click.pass_context
def chat(
    ctx: click.Context,
    engine_key: str | None,
    model_name: str | None,
    agent_name: str | None,
    tools: str | None,
    system_prompt: str | None,
    tui_mode: bool,
    fullscreen: bool | None,
) -> None:
    """Start an interactive multi-turn chat session.

    Commands during chat:
      /quit, /exit  — end session
      /clear        — clear conversation history
      /model        — show current model
      /help         — show available commands
      /history      — show conversation history
    """
    # `grandpa chat` typed at a real terminal opens the same full-screen
    # interface as bare `grandpa`. The interface itself (and the plain
    # fallback) call this command with --no-fullscreen, so this never loops.
    if _open_fullscreen_interface(ctx, fullscreen):
        from grandpa.interface.tui import main as tui_main

        interface_args: list[str] = []
        for flag, value in (
            ("--engine", engine_key),
            ("--model", model_name),
            ("--agent", agent_name),
            ("--tools", tools),
            ("--system", system_prompt),
        ):
            if value:
                interface_args += [flag, value]
        raise SystemExit(tui_main(interface_args))

    console = Console(stderr=True, theme=CHAT_THEME)

    config = load_config()
    config_recovery_warnings = consume_config_recovery_warnings()

    if fullscreen is None:
        if ctx.obj and ctx.obj.get("fullscreen") is not None:
            fullscreen = ctx.obj["fullscreen"]
        elif getattr(config, "fullscreen", None) is not None:
            fullscreen = config.fullscreen
        else:
            fullscreen = sys.stdout.isatty() and sys.stdin.isatty()
    from grandpa.memory.profile import ensure_profile

    config = ensure_profile(console=console, config=config)
    username = resolve_display_name(config)

    # Resolve engine
    from grandpa.brain.engine import get_engine
    from grandpa.brain.intelligence import register_builtin_models

    register_builtin_models()

    resolved = get_engine(config, engine_key)
    if resolved is None:
        console.print("[red]No inference engine available.[/red]")
        sys.exit(1)

    engine_name, engine = resolved
    if engine_key is None and model_name is None:
        from grandpa.memory.profile import repair_runtime_configuration

        try:
            installed_models = list(engine.list_models())
        except Exception:
            installed_models = []
        config = repair_runtime_configuration(
            config,
            resolved_engine=engine_name,
            available_models=installed_models,
        )
        username = resolve_display_name(config)
    model = model_name or config.intelligence.default_model
    if not model:
        from grandpa.brain.engine import discover_engines, discover_models

        all_engines = discover_engines(config)
        all_models = discover_models(all_engines)
        engine_models = all_models.get(engine_name, [])
        if engine_models:
            model = engine_models[0]
        else:
            console.print("[red]No model available.[/red]")
            sys.exit(1)

    # Resolve agent (optional)
    agent = None
    agent_key = agent_name or config.agent.default_agent
    if agent_key and agent_key != "none":
        try:
            from grandpa.brain.agents import load_builtin_agents

            load_builtin_agents()
            from grandpa.platform.core.events import EventBus
            from grandpa.platform.core.registry import AgentRegistry

            if AgentRegistry.contains(agent_key):
                agent_cls = AgentRegistry.get(agent_key)
                kwargs: dict = {"bus": EventBus()}

                if getattr(agent_cls, "accepts_tools", False):
                    tool_names_list = resolve_tool_names(
                        tools,
                        getattr(config.tools, "enabled", None),
                        getattr(config.agent, "tools", None),
                    )
                    if tool_names_list:
                        from grandpa.actions.tools import load_builtin_tools

                        load_builtin_tools()
                        from grandpa.actions.tools._stubs import BaseTool
                        from grandpa.platform.core.registry import ToolRegistry

                        tool_instances = []
                        for tname in tool_names_list:
                            if ToolRegistry.contains(tname):
                                tcls = ToolRegistry.get(tname)
                                if isinstance(tcls, type) and issubclass(
                                    tcls, BaseTool
                                ):
                                    tool_instances.append(tcls())
                                elif isinstance(tcls, BaseTool):
                                    tool_instances.append(tcls)
                        if tool_instances:
                            kwargs["tools"] = tool_instances
                    kwargs["max_turns"] = config.agent.max_turns

                    def _confirm(prompt: str) -> bool:
                        console.print(
                            f"[yellow]Confirm:[/yellow] {prompt} [y/N] ",
                            end="",
                        )
                        ans = input().strip().lower()
                        return is_yes(ans)

                    kwargs["interactive"] = True
                    kwargs["confirm_callback"] = _confirm
                agent = agent_cls(engine, model, **kwargs)
        except Exception as exc:
            console.print(f"[yellow]Agent '{agent_key}' failed: {exc}[/yellow]")

    def _confirm_desktop_action(spec: str, permission: str) -> bool:
        """Prompt before Grandpa sends synthetic keyboard/mouse input.

        Handed to ``handle_local_action`` so the confirm-required tier in
        the automation service can be satisfied instead of always
        cancelling. Signature matches that module's ConfirmationCallback.
        """
        console.print(
            f"[yellow]Confirm desktop action:[/yellow] {spec} ({permission}) [y/N] ",
            end="",
        )
        try:
            ans = input().strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        return is_yes(ans)

    def _clock_request(kind: str):
        """The clock action, rated from the catalogue like every other."""
        from grandpa.actions.action_layer.catalogue import get
        from grandpa.actions.action_layer.model import ActionRequest, Origin

        spec = get("datetime_now")
        return ActionRequest(
            "datetime_now",
            {"kind": kind},
            origin=Origin.USER_CHAT,
            risk=spec.risk,
            requires_confirmation=spec.requires_confirmation,
        )

    def _confirm_chat_action(spec: str, permission: str, *, label: str) -> bool:
        """Ask in the chat session before something happens for real.

        Same shape as _confirm_desktop_action. What would happen is shown in
        full first: in chat it was the model, not the user, that chose it.
        """
        from rich.markup import escape

        # Escaped: Rich read "[y/N]" as a markup tag and printed nothing, so the
        # question appeared without its answer hint; a spec with brackets in it
        # (a parameter value) was mangled the same way.
        console.print(
            f"[yellow]{label}:[/yellow] {escape(spec)} ({escape(permission)}) "
            + escape("[y/N] "),
            end="",
        )
        try:
            ans = input().strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        return is_yes(ans)

    def _confirm_browser_action(spec: str, permission: str) -> bool:
        """Prompt before Grandpa navigates the user's real browser."""
        return _confirm_chat_action(spec, permission, label="Confirm browser action")

    def _confirm_local_change(spec: str, permission: str) -> bool:
        """Prompt before Grandpa deletes or changes something local."""
        return _confirm_chat_action(spec, permission, label="Confirm")

    def _confirm_action(action: str, parameters, risk) -> bool:
        """The action layer's confirm callback, worded as chat always worded it.

        The layer hands over the action, its resolved parameters and its tier;
        chat turns that into the same sentence the notes handler printed, so a
        migrated domain reads no differently to the user.
        """
        plan = parameters.get("_plan")
        if plan:
            # A domain that asks for itself supplies the sentence, because only
            # it knows what it found -- "Archive 1 download (6 B)?".
            spec = str(plan)
        elif action in _PLAIN_QUESTIONS:
            # spoken by the orb: a sentence, not "system_lock"
            spec = _PLAIN_QUESTIONS[action]
        elif action == "memory_clear":
            spec = "Erase everything Grandpa remembers about you?"
        elif action == "notes_delete":
            spec = f'Delete note "{parameters.get("title", "")}"?'
        else:
            detail = ", ".join(f"{k}={v!r}" for k, v in sorted(parameters.items()))
            spec = action + (f" ({detail})" if detail else "")
        if action.startswith("browser_") or action == "open_app":
            # Wave 2's wording, kept: a navigation prompt says so. open_app is
            # here because the only time it asks is a browser launch -- that is
            # the rule the application service applies.
            return _confirm_browser_action(spec, f"{risk.value} risk")
        return _confirm_local_change(spec, f"{risk.value} risk")

    def _confirm_user_action(action: str, parameters, risk) -> bool:
        """For a request parsed from the user's own words: opening the browser
        or a search needs no second yes (see grandpa.platform.core.risk_policy)."""
        from grandpa.platform.core.risk_policy import user_request_needs_no_question

        if user_request_needs_no_question(action, parameters):
            return True
        return _confirm_action(action, parameters, risk)

    history: List[Message] = []
    if system_prompt:
        history.append(Message(role=Role.SYSTEM, content=system_prompt))

    tui_session = None

    # Print banner
    with alternate_screen(enabled=fullscreen):
        console.print()
        if tui_mode:
            from grandpa.interface.cli.interactive_tui import (
                InteractiveSession,
                render_startup_header,
                set_terminal_title,
            )

            set_terminal_title()
            tui_session = InteractiveSession(
                console=console,
                config=config,
                engine_name=engine_name,
                engine=engine,
                model=model,
                history=history,
                system_prompt=system_prompt,
                username=username,
            )
            render_startup_header(tui_session)
        else:
            render_chat_home(
                console=console,
                engine=engine_name,
                model=model,
                agent=agent_key or "direct",
            )

        for warning in config_recovery_warnings:
            render_assistant_response(console, Text(warning, style="yellow"))

        from grandpa.memory.memory_context import MemoryStore as PersonalMemoryStore
        from grandpa.memory.memory_recovery import (
            MemoryRecoveryError,
            consume_memory_recovery_warnings,
        )

        try:
            PersonalMemoryStore().close()
        except MemoryRecoveryError as exc:
            render_assistant_response(console, Text(str(exc), style="yellow"))

        for warning in consume_memory_recovery_warnings():
            render_assistant_response(console, Text(warning, style="yellow"))

        console.print()

        from grandpa.actions.automation import ScreenAutomationService

        # Screen Automation asks through chat's own prompt, at the moment it
        # acts. It used to return "Yes / No" as text and wait for the next turn,
        # which is consent for a desktop that may have changed since.
        automation_service = ScreenAutomationService(confirm=_confirm_local_change)

        # REPL loop
        # V1-T5: tools on by default; [tools] chat_tool_loop = false restores
        # the plain reply. An agent named with --agent keeps its own path; the
        # configured default agent ("simple", a plain chat agent) is what the
        # loop replaces, and it still answers when the model has no tools.
        use_tool_loop = (
            bool(getattr(config.tools, "chat_tool_loop", True)) and not agent_name
        )
        tool_loop_notice_shown = False
        # Set when a model would not fit in free memory: the same message is
        # answered again by the next smaller Grandpa model, without asking.
        retry_input: str | None = None
        # "open a new tab, go back, refresh": the parts after the first wait
        # here and run one by one, before anything new is read.
        queued_commands: list[str] = []
        retries_left = 2
        warmed_model: str | None = None
        while True:
            if use_tool_loop and model != warmed_model and retry_input is None:
                warmed_model = model
                _warm_up_in_background(engine, engine_name, model)
            retrying = retry_input is not None
            if retrying:
                user_input, retry_input = retry_input, None
            elif queued_commands:
                user_input = queued_commands.pop(0)
            elif tui_mode:
                retries_left = 2
                from grandpa.interface.cli.interactive_tui import (
                    interactive_prompt,
                    tui_history_path,
                )

                user_input = read_chat_input(
                    interactive_prompt(tui_session),
                    history_path=tui_history_path(),
                    multiline=True,
                )
            else:
                retries_left = 2
                user_input = read_chat_input(user_prompt(username))

            if user_input is None:
                render_status_message(console, FAREWELL_TEXT)
                if fullscreen:
                    import time

                    time.sleep(1.0)
                break

            user_input = user_input.strip()
            if not user_input:
                continue

            if not retrying:
                render_user_message(console, user_input, username=username)
                console.print()
            user_input = expand_namespaced_command(user_input)

            # Handle slash commands
            cmd = user_input.lower()
            if tui_session is not None and cmd.startswith("/"):
                from grandpa.interface.cli.interactive_tui import (
                    INTERACTIVE_COMMANDS,
                )

                previous_engine = tui_session.engine
                previous_model = tui_session.model
                result = INTERACTIVE_COMMANDS.dispatch(tui_session, user_input)
                if result.handled:
                    engine_name = tui_session.engine_name
                    engine = tui_session.engine
                    model = tui_session.model
                    history = tui_session.history
                    if agent is not None and (
                        engine is not previous_engine or model != previous_model
                    ):
                        agent = None
                    if tui_session.clear_requested:
                        console.clear()
                        tui_session.clear_requested = False
                    if tui_session.should_exit:
                        render_status_message(console, FAREWELL_TEXT)
                        if fullscreen:
                            import time

                            time.sleep(1.0)
                        break
                    if result.message:
                        render_assistant_response(console, result.message)
                    continue
            if cmd == "/":
                continue
            if cmd in ("exit", "quit", "/quit", "/exit", "/q"):
                render_status_message(console, FAREWELL_TEXT)
                if fullscreen:
                    import time

                    time.sleep(1.0)
                break
            elif cmd == "/clear":
                history = []
                if system_prompt:
                    history.append(Message(role=Role.SYSTEM, content=system_prompt))
                render_assistant_response(console, "History cleared.")
                continue
            elif cmd == "/model" or cmd.startswith("/model "):
                requested_model = (
                    user_input.split(maxsplit=1)[1].strip()
                    if len(user_input.split(maxsplit=1)) > 1
                    else ""
                )
                if requested_model:
                    model = requested_model
                    render_assistant_response(console, f"Model changed to {model}.")
                    continue

                models = _get_available_models(engine)

                if not models:
                    render_assistant_response(
                        console, "No models found in model registry."
                    )
                    continue

                selected = select_from_list("Select Model", models)

                if selected:
                    model = selected
                    render_assistant_response(console, f"Model changed to {model}.")

                continue
            elif cmd == "/help":
                render_assistant_prefix(console)
                render_help(console)
                continue
            elif cmd.startswith("/help "):
                render_assistant_response(
                    console,
                    _handle_help_slash_command(user_input) or "Unknown help topic.",
                )
                continue
            elif cmd == "/history":
                if not history:
                    render_assistant_response(console, "No history yet.")
                else:
                    lines = []
                    for msg in history:
                        role_str = (
                            msg.role if isinstance(msg.role, str) else msg.role.value
                        )
                        role = role_str.upper()
                        lines.append(f"{role}: {msg.content[:200]}")
                    render_assistant_response(console, "\n".join(lines))
                continue
            elif cmd.startswith("/memory"):
                render_assistant_response(
                    console,
                    _handle_memory_slash_command(user_input)
                    or "Unknown memory command.",
                )
                continue
            elif cmd.startswith("/reminders"):
                render_assistant_response(
                    console,
                    _handle_reminders_slash_command(user_input)
                    or "Unknown reminder command.",
                )
                continue
            elif cmd.startswith("/notes"):
                render_assistant_response(
                    console,
                    _handle_notes_slash_command(user_input) or "Unknown Notes command.",
                )
                continue
            elif cmd.startswith("/downloads"):
                render_assistant_response(
                    console,
                    _handle_downloads_slash_command(user_input)
                    or "Unknown Downloads command.",
                )
                continue
            elif cmd.startswith("/search"):
                render_assistant_response(
                    console,
                    _handle_search_slash_command(user_input)
                    or "Unknown Search command.",
                )
                continue
            elif cmd.startswith("/apps"):
                render_assistant_response(
                    console,
                    _handle_apps_slash_command(user_input)
                    or "Unknown applications command.",
                )
                continue
            elif cmd.startswith("/files"):
                render_assistant_response(
                    console,
                    _handle_files_slash_command(user_input) or "Unknown file command.",
                )
                continue
            elif cmd.startswith("/browser"):
                render_assistant_response(
                    console,
                    _handle_browser_slash_command(
                        user_input, confirm=_confirm_browser_action
                    )
                    or "Unknown browser command.",
                )
                continue
            elif cmd.startswith("/gmail"):
                render_assistant_response(
                    console,
                    _handle_gmail_slash_command(user_input) or "Unknown Gmail command.",
                )
                continue
            elif cmd.startswith("/calendar"):
                render_assistant_response(
                    console,
                    _handle_calendar_slash_command(user_input)
                    or "Unknown Calendar command.",
                )
                continue
            elif cmd.startswith("/"):
                module_help = _handle_module_slash_command(user_input)
                if module_help is not None:
                    render_assistant_response(console, module_help)
                else:
                    render_assistant_response(
                        console, _unknown_slash_command_message(user_input)
                    )
                continue

            from grandpa.brain.core_ai_brain import (
                build_brain_context,
                process_user_message,
                record_assistant_outcome,
            )
            from grandpa.memory.memory_context import (
                build_personal_memory_context,
                capture_natural_personal_fact,
                remember_conversation,
            )

            remember_conversation("user", user_input)
            brain_analysis = process_user_message(user_input)
            effective_user_input = brain_analysis.effective_text
            # A message with attached files goes straight to the model: the
            # phrase routes below would answer "what's in this file?" by
            # opening a file, never reading the contents already attached.
            from grandpa.interface.tui.helpers import ATTACHMENT_INTRO

            has_attachment = ATTACHMENT_INTRO in user_input
            if not has_attachment:
                capture_natural_personal_fact(effective_user_input)

            if not has_attachment:
                # Short commands go straight to their action (volume, battery,
                # weather, latest download, a new file...), Thanglish verbs are
                # read as English, and a list of commands runs one by one.
                from grandpa.interface.cli._quick_route import (
                    normalize_thanglish,
                    quick_request,
                    split_commands,
                )

                if len(re.sub(r"\W", "", effective_user_input)) <= 1:
                    # "V": a fragment the microphone caught, not a request. The
                    # model turned it into a volume report; nothing is better.
                    render_assistant_response(
                        console, Markdown("I didn't catch that. Say it again?")
                    )
                    continue
                parts = split_commands(effective_user_input)
                if parts:
                    effective_user_input = parts[0]
                    queued_commands.extend(parts[1:])
                effective_user_input = normalize_thanglish(effective_user_input)
                # speech ends sentences with "."; a search for "weather." is wrong
                if not effective_user_input.rstrip().endswith("..."):
                    effective_user_input = effective_user_input.rstrip().rstrip(".!")
                quick = quick_request(effective_user_input)
                if quick is not None:
                    quick_result = execute_action(quick, _confirm_user_action)
                    if quick.action == "web_search" and quick_result.success:
                        quick_result = _answer_from_search(
                            engine, model, effective_user_input, quick_result
                        )
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=quick_result.message)
                    )
                    remember_conversation("assistant", quick_result.message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=quick_result.message,
                        kind="local",
                        target=quick.action,
                        status="handled" if quick_result.success else "error",
                    )
                    render_assistant_response(console, Markdown(quick_result.message))
                    continue

            if not has_attachment:
                from grandpa.brain.prompt.identity import resolve_identity_response

                identity_message = resolve_identity_response(
                    effective_user_input,
                    model=model,
                )
                if identity_message is not None:
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=identity_message)
                    )
                    remember_conversation("assistant", identity_message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=identity_message,
                        kind="identity",
                        target=None,
                        status="handled",
                    )
                    render_assistant_response(console, Markdown(identity_message))
                    continue

                # Lock, sleep, restart, shut down and emptying the Recycle Bin go
                # to the action layer below, which asks a plain yes/no and runs
                # on yes. The older pipeline here staged them behind an approval
                # code nobody can say ("Approval required before running ...").
                from grandpa.interface.cli._desktop_route import build_desktop_request

                power_request, _ = build_desktop_request(effective_user_input)
                natural_intent_message = (
                    None
                    if power_request is not None and power_request.action in _ASK_YES_NO_ACTIONS
                    else _handle_natural_assistant_intent(
                        effective_user_input,
                        automation_service=automation_service,
                        browser_confirm=_confirm_browser_action,
                        user_said_it=True,
                    )
                )
                if natural_intent_message is not None:
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=natural_intent_message)
                    )
                    remember_conversation("assistant", natural_intent_message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=natural_intent_message,
                        kind="local",
                        target=None,
                        status="handled",
                    )
                    render_assistant_response(console, Markdown(natural_intent_message))
                    continue

                # Reminders are migrated. This branch stays first, as it always
                # was: whichever parser claims the phrase decides which store it
                # lands in, and changing that is a separate task.
                reminder_request, reminder_subject = build_reminder_request(
                    effective_user_input
                )
                reminder_message = None
                if reminder_request is not None:
                    reminder_result = execute_action(reminder_request, _confirm_action)
                    reminder_message = reminder_reply(reminder_result)
                if reminder_message is not None:
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=reminder_message)
                    )
                    remember_conversation("assistant", reminder_message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=reminder_message,
                        kind="reminder",
                        target=None,
                        status="handled",
                    )
                    render_assistant_response(console, Markdown(reminder_message))
                    continue

                # Notes is migrated: parsed here, but decided and performed by the
                # action layer, which rates the risk, asks, and audits.
                notes_request, parsed_note = build_notes_request(effective_user_input)
                if notes_request is not None:
                    notes_result = execute_action(notes_request, _confirm_action)
                    notes_message = notes_reply(notes_result)
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(Message(role=Role.ASSISTANT, content=notes_message))
                    remember_conversation("assistant", notes_message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=notes_message,
                        kind="notes",
                        target=parsed_note.query if parsed_note else None,
                        status=notes_status(notes_result),
                    )
                    render_assistant_response(console, Markdown(notes_message))
                    continue

                # Downloads is migrated. It asks for itself, through the layer's
                # callback, because only the scan knows how many files are involved.
                downloads_request, parsed_download = build_downloads_request(
                    effective_user_input
                )
                if downloads_request is not None:
                    downloads_result = execute_action(
                        downloads_request, _confirm_action
                    )
                    downloads_message = downloads_reply(downloads_result)
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=downloads_message)
                    )
                    remember_conversation("assistant", downloads_message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=downloads_message,
                        kind="downloads",
                        target=parsed_download.query if parsed_download else None,
                        status=downloads_status(downloads_result),
                    )
                    render_assistant_response(console, Markdown(downloads_message))
                    continue

                # Web search is migrated.
                search_request, parsed_search = build_web_search_request(
                    effective_user_input
                )
                if search_request is not None:
                    search_result = execute_action(search_request, _confirm_action)
                    search_message = web_search_reply(search_result)
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(Message(role=Role.ASSISTANT, content=search_message))
                    remember_conversation("assistant", search_message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=search_message,
                        kind="web_search",
                        target=parsed_search.query.text
                        if parsed_search and parsed_search.query
                        else None,
                        status=web_search_status(search_result),
                    )
                    render_assistant_response(console, Markdown(search_message))
                    continue

                # Memory is migrated. It had no structured seam, so one was
                # extracted first; the parser is still memory_context's.
                memory_request, memory_subject = build_memory_request(
                    effective_user_input
                )
                if memory_request is not None:
                    memory_result = execute_action(memory_request, _confirm_action)
                    memory_message = memory_reply(memory_result)
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(Message(role=Role.ASSISTANT, content=memory_message))
                    remember_conversation("assistant", memory_message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=memory_message,
                        kind="memory",
                        target=memory_target(memory_result, memory_subject),
                        status=memory_status(memory_result),
                    )
                    render_assistant_response(console, Markdown(memory_message))
                    continue

                # Calendar is migrated. It asks for itself, like downloads.
                calendar_request, parsed_event = build_calendar_request(
                    effective_user_input
                )
                if calendar_request is not None:
                    calendar_result = execute_action(calendar_request, _confirm_action)
                    calendar_message = google_reply(calendar_result, "calendar")
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=calendar_message)
                    )
                    remember_conversation("assistant", calendar_message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=calendar_message,
                        kind="calendar",
                        target=getattr(parsed_event, "query", None) or None,
                        status=google_status(calendar_result),
                    )
                    render_assistant_response(console, Markdown(calendar_message))
                    continue

                # Mail is migrated, and asks for itself too.
                gmail_request, parsed_mail = build_gmail_request(effective_user_input)
                if gmail_request is not None:
                    gmail_result = execute_action(gmail_request, _confirm_action)
                    gmail_message = google_reply(gmail_result, "gmail")
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(Message(role=Role.ASSISTANT, content=gmail_message))
                    remember_conversation("assistant", gmail_message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=gmail_message,
                        kind="gmail",
                        target=getattr(parsed_mail, "query", None) or None,
                        status=google_status(gmail_result),
                    )
                    render_assistant_response(console, Markdown(gmail_message))
                    continue

                # Reading the visible page, migrated. See cli/_awareness_route.py.
                from grandpa.interface.cli._awareness_route import (
                    build_awareness_request,
                )

                awareness_request, _awareness_parsed = build_awareness_request(
                    effective_user_input
                )
                if awareness_request is not None:
                    awareness_result = execute_action(
                        awareness_request, _confirm_action
                    )
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=awareness_result.message)
                    )
                    remember_conversation("assistant", awareness_result.message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=awareness_result.message,
                        kind="browser_awareness",
                        target=str(awareness_result.data.get("url") or "") or None,
                        status=str(awareness_result.data.get("status") or ""),
                    )
                    render_assistant_response(
                        console, Markdown(awareness_result.message)
                    )
                    continue

                # The browser, migrated. Parsed here, decided and performed by the
                # layer; see cli/_browser_route.py.
                from grandpa.interface.cli._browser_route import build_browser_request

                browser_request, browser_parsed = build_browser_request(
                    effective_user_input
                )
                if browser_request is not None:
                    browser_result = execute_action(browser_request, _confirm_user_action)
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=browser_result.message)
                    )
                    remember_conversation("assistant", browser_result.message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=browser_result.message,
                        kind="browser",
                        target=str(browser_result.data.get("url") or "")
                        or (browser_parsed.target if browser_parsed else None),
                        status=str(browser_result.data.get("status") or ""),
                    )
                    render_assistant_response(console, Markdown(browser_result.message))
                    continue

                # The desktop, migrated. The parser already named a pc_control
                # action; the catalogue has every one of them, so the executor path
                # behind it was a second way of doing what the layer does. See
                # cli/_desktop_route.py.
                from grandpa.interface.cli._desktop_route import build_desktop_request

                desktop_request, desktop_parsed = build_desktop_request(
                    effective_user_input
                )
                if desktop_request is not None:
                    desktop_result = execute_action(desktop_request, _confirm_action)
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=desktop_result.message)
                    )
                    remember_conversation("assistant", desktop_result.message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=desktop_result.message,
                        kind="desktop",
                        target=desktop_parsed.target if desktop_parsed else None,
                        status=str(desktop_result.data.get("status") or ""),
                    )
                    render_assistant_response(console, Markdown(desktop_result.message))
                    continue

                from grandpa.actions.local import handle_local_action

                # Migrated actions are asked inline, as the tool loop asks. Shapes
                # still on the legacy dispatch keep chat's two-turn "yes" -- which
                # is deferred consent, so chat opts in with its own origin.
                local_action = handle_local_action(
                    effective_user_input,
                    confirm=_confirm_desktop_action,
                    deferred_origin="chat",
                )
                if not local_action.should_fallback:
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=local_action.message)
                    )
                    remember_conversation("assistant", local_action.message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=local_action.message,
                        kind=local_action.kind,
                        target=local_action.target,
                        status=local_action.status,
                    )
                    render_assistant_response(console, Markdown(local_action.message))
                    continue

                # File operations, migrated. grandpa.actions.files owns them; the layer
                # rates them and asks. See cli/_files_route.py.
                from grandpa.interface.cli._files_route import build_file_request

                file_request, file_parsed = build_file_request(effective_user_input)
                if file_request is not None:
                    file_result = execute_action(file_request, _confirm_action)
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=file_result.message)
                    )
                    remember_conversation("assistant", file_result.message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=file_result.message,
                        kind="file",
                        target=str(file_result.data.get("path") or "")
                        or (file_parsed.source if file_parsed else None),
                        status=str(file_result.data.get("status") or ""),
                    )
                    render_assistant_response(console, Markdown(file_result.message))
                    continue

                # What is left of the old file branch is not file *operations*: it
                # is file_assistant's own intelligence -- recent files, document
                # search, summaries. A separate domain, catalogued separately; see
                # the phase report.
                from grandpa.actions.file_assistant import handle_file_command

                file_action = handle_file_command(effective_user_input)
                if not file_action.should_fallback:
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=file_action.message)
                    )
                    remember_conversation("assistant", file_action.message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=file_action.message,
                        kind=getattr(file_action, "kind", "file"),
                        target=getattr(file_action, "target", None),
                        status=file_action.status,
                    )
                    render_assistant_response(console, Markdown(file_action.message))
                    continue

                # Routines and recurring reminders, migrated. A different store
                # from the branch above; see cli/_reminders_route.py.
                routine_request, routine_name = build_routine_request(
                    effective_user_input
                )
                if routine_request is not None:
                    routine_result = execute_action(routine_request, _confirm_action)
                    routine_message = reminder_reply(routine_result)
                    history.append(Message(role=Role.USER, content=user_input))
                    history.append(
                        Message(role=Role.ASSISTANT, content=routine_message)
                    )
                    remember_conversation("assistant", routine_message)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=routine_message,
                        kind="routine",
                        target=routine_name,
                        status=reminder_status(routine_result),
                    )
                    render_assistant_response(console, Markdown(routine_message))
                    continue

                # The clock is migrated: parsed here, answered by the layer.
                from grandpa.platform.core.runtime_context import parse_datetime_intent

                dt_kind = parse_datetime_intent(effective_user_input)
                dt_resp = None
                if dt_kind is not None:
                    dt_result = execute_action(_clock_request(dt_kind), _confirm_action)
                    dt_resp = dt_result.message
                if dt_resp:
                    history.append(
                        Message(role=Role.USER, content=effective_user_input)
                    )
                    history.append(Message(role=Role.ASSISTANT, content=dt_resp))
                    remember_conversation("user", effective_user_input)
                    remember_conversation("assistant", dt_resp)
                    record_assistant_outcome(
                        brain_analysis,
                        assistant_text=dt_resp,
                        kind="local",
                        target=None,
                        status="handled",
                    )
                    render_assistant_response(console, Markdown(dt_resp))
                    continue

            # Add user message
            history.append(Message(role=Role.USER, content=effective_user_input))

            # Generate response
            try:
                model_history = [
                    Message(
                        role=Role.SYSTEM, content=build_brain_context(brain_analysis)
                    ),
                ]
                personal_context = build_personal_memory_context(effective_user_input)
                if personal_context:
                    model_history.append(
                        Message(role=Role.SYSTEM, content=personal_context)
                    )
                model_history.extend(history)
                thinking = ThinkingAnimation(console)
                streamed = False
                thinking.start()
                try:
                    content = None
                    from_tool_loop = False
                    # Attached files: answer from the contents, no tools. A
                    # small model otherwise calls file_read on the file's name.
                    if use_tool_loop and not has_attachment:
                        # V1-T5: free text no local route claimed goes to the
                        # action layer's tool loop, so the model can act. Every
                        # action still passes the executor and chat's confirm
                        # callback; the spinner pauses while a question is on
                        # screen. A model that cannot call tools answers the
                        # old way below.
                        from grandpa.interface.cli._tool_loop import chat_tool_turn

                        def _confirm_in_loop(action, parameters, risk):
                            thinking.stop()
                            try:
                                return _confirm_action(action, parameters, risk)
                            finally:
                                thinking.start()

                        content = chat_tool_turn(
                            effective_user_input,
                            engine=engine,
                            model=model,
                            history=_recent_exchanges(history[:-1]),
                            confirm_callback=_confirm_in_loop,
                            console=console,
                        )
                        from_tool_loop = content is not None
                        if content is None and not tool_loop_notice_shown:
                            tool_loop_notice_shown = True
                            console.print(
                                f"[dim]{model} cannot call tools, so chat is "
                                "answering without them.[/dim]"
                            )
                    if content is not None:
                        pass
                    elif agent is not None:
                        from grandpa.brain.agents._stubs import AgentContext

                        # The agent gets the conversation, not just this turn.
                        # It took `effective_user_input` alone, so every turn
                        # was a fresh single-turn prompt: dumped from a real
                        # session, request 2 was [system, "salem"] and nothing
                        # else, and the model read an answer to its own
                        # question as a greeting. model_history was built
                        # directly above and used only by the branch below.
                        #
                        # Nothing new is stored. AgentContext.conversation
                        # already exists and BaseAgent._build_messages already
                        # extends the request with it; the call site simply
                        # never passed one.
                        response = agent.run(
                            effective_user_input,
                            context=AgentContext(
                                conversation=Conversation(
                                    messages=_recent_exchanges(history)
                                )
                            ),
                        )
                        content = (
                            response.content
                            if hasattr(response, "content")
                            else str(response)
                        )
                    elif getattr(engine, "supports_streaming", False) is True:
                        streamed = True
                        content = asyncio.run(
                            _stream_engine_response(
                                engine,
                                model_history,
                                model=model,
                                console=console,
                                thinking=thinking,
                            )
                        )
                    else:
                        result = engine.generate(model_history, model=model)
                        content = (
                            result.get("content", "")
                            if isinstance(result, dict)
                            else str(result)
                        )
                finally:
                    thinking.stop()
                content = clean_assistant_response(content)
                if not from_tool_loop and not has_attachment:
                    # No tool could run on this path, so a reply saying
                    # "volume set to 50%" is untrue: say so instead.
                    from grandpa.platform.core.claims import honest_reply

                    guarded = honest_reply(content, acted=False)
                    if guarded != content:
                        content, streamed = guarded, False
                from grandpa.brain.prompt.identity import (
                    drop_help_desk_filler,
                    scrub_model_names,
                )

                scrubbed = drop_help_desk_filler(
                    scrub_model_names(content, effective_user_input)
                )
                if scrubbed != content:
                    content, streamed = scrubbed, False
                remember_conversation("assistant", content)
                record_assistant_outcome(
                    brain_analysis,
                    assistant_text=content,
                    kind="assistant",
                    target=None,
                    status="handled",
                )

                history.append(Message(role=Role.ASSISTANT, content=content))
                if not streamed:
                    render_assistant_response(console, Markdown(content))
            except EngineModelNotFoundError as exc:
                render_assistant_response(
                    console,
                    Text(_model_not_found_message(engine_name, exc), style="red"),
                )
                if engine_name == "ollama":
                    model_to_pull = exc.model
                    if not click.confirm(f'Pull "{model_to_pull}" now?', default=False):
                        render_assistant_response(
                            console,
                            Text(_model_pull_guidance(model_to_pull), style="yellow"),
                        )
                        if tui_mode:
                            continue
                        raise click.exceptions.Exit(code=1) from exc
                    render_assistant_response(
                        console,
                        Text(f'Pulling "{model_to_pull}" from Ollama...', style="cyan"),
                    )
                    try:
                        engine.pull_model(model_to_pull)
                    except EngineConnectionError as pull_exc:
                        render_assistant_response(
                            console,
                            Text(
                                _engine_unavailable_message(engine_name, pull_exc),
                                style="red",
                            ),
                        )
                        if tui_mode:
                            continue
                        raise click.exceptions.Exit(code=1) from pull_exc
                    except EngineModelPullError as pull_exc:
                        _log_generation_exception(pull_exc)
                        render_assistant_response(
                            console,
                            Text(
                                f'Could not install model "{model_to_pull}": {pull_exc}\n'
                                "Check the model name with: ollama list",
                                style="red",
                            ),
                        )
                        if tui_mode:
                            continue
                        raise click.exceptions.Exit(code=1) from pull_exc
                    except Exception as pull_exc:
                        _log_generation_exception(pull_exc)
                        render_assistant_response(
                            console,
                            Text(
                                f'Could not install model "{model_to_pull}". '
                                "Check Grandpa's log for details.",
                                style="red",
                            ),
                        )
                        if tui_mode:
                            continue
                        raise click.exceptions.Exit(code=1) from pull_exc
                    render_assistant_response(
                        console,
                        Text(
                            f'Model "{model_to_pull}" was installed. '
                            "You can retry your message now.",
                            style="green",
                        ),
                    )
                    if tui_mode:
                        continue
                    raise click.exceptions.Exit(code=1) from exc
                if tui_mode:
                    continue
                raise click.exceptions.Exit(code=1) from exc
            except EngineConnectionError as exc:
                _log_generation_exception(exc)
                render_assistant_response(
                    console,
                    Text(_engine_unavailable_message(engine_name, exc), style="red"),
                )
                if tui_mode:
                    continue
                raise click.exceptions.Exit(code=1) from exc
            except EngineModelLoadError as exc:
                _log_generation_exception(exc)
                smaller = (
                    _smaller_model_that_fits(engine, model, exc)
                    if retries_left > 0
                    else None
                )
                if smaller is not None:
                    retries_left -= 1
                    render_assistant_response(
                        console,
                        Text(
                            f"{_model_label(model)} does not fit in free memory "
                            f"right now, so {_model_label(smaller)} ({smaller}) "
                            "is answering. "
                            f"Close some apps and use /model {_model_role_name(model)} to go back.",
                            style="yellow",
                        ),
                    )
                    model = smaller
                    if tui_session is not None:
                        tui_session.model = smaller
                    if history and history[-1].role == Role.USER:
                        history.pop()
                    retry_input = user_input
                    continue
                render_assistant_response(
                    console,
                    Text(_model_load_failure_message(exc), style="red"),
                )
                if tui_mode:
                    continue
                raise click.exceptions.Exit(code=1) from exc
            except KeyboardInterrupt:
                render_assistant_response(
                    console,
                    Text("Generation interrupted.", style="dim"),
                )
            except Exception as exc:
                _log_generation_exception(exc)
                cause = clean_error_message(exc, fallback=GENERATION_ERROR_MESSAGE)
                render_assistant_response(console, Text(cause, style="red"))
            finally:
                pass


def _warm_up_in_background(engine, engine_name: str, model: str) -> None:
    """Let Ollama read the request opening while the user types (see warm_up)."""
    import os
    import threading

    if engine_name != "ollama" or os.environ.get("GRANDPA_NO_WARMUP"):
        return
    from grandpa.actions.action_layer.loop import warm_up

    threading.Thread(
        target=warm_up, args=(engine, model), name="grandpa-warm-up", daemon=True
    ).start()


def _model_label(tag: str) -> str:
    from grandpa.brain.intelligence.grandpa_models import get_model_role

    entry = get_model_role(tag)
    return entry.display_name if entry else tag


def _model_role_name(tag: str) -> str:
    from grandpa.brain.intelligence.grandpa_models import get_model_role

    entry = get_model_role(tag)
    return entry.role if entry else tag


def _smaller_model_that_fits(engine, model: str, exc: Exception) -> str | None:
    """The next smaller installed Grandpa model, when ``model`` ran out of memory.

    Follows each role's ``fallback_role`` (brain -> fast -> mini). Only for
    memory failures: any other load error is shown as it is.
    """
    if "memory" not in str(exc).lower():
        return None
    from grandpa.brain.intelligence.grandpa_models import get_model_role

    try:
        installed = {str(name).strip() for name in engine.list_models()}
    except Exception:  # noqa: BLE001
        return None
    installed |= {name.removesuffix(":latest") for name in installed}
    entry = get_model_role(model)
    while entry is not None and entry.fallback_role:
        entry = get_model_role(entry.fallback_role)
        if entry is not None and (
            entry.ollama_tag in installed
            or entry.ollama_tag.removesuffix(":latest") in installed
        ):
            return entry.ollama_tag
    return None


__all__ = ["chat"]
