"""Grandpa's full-screen terminal interface (bare ``grandpa``).

The layout follows the terminal assistants people already know (Claude Code,
Gemini CLI, opencode): the conversation scrolls in the middle, a framed input
box sits at the bottom, slash commands pop up as you type ``/``, and a status
line says what Grandpa is doing. On top of that, things those tools don't do:

* **Talk instead of typing** (F2): speak, and the words land in the input box.
* **Hear the reply** (F4 or ``/speak``): Grandpa reads replies in its own voice.
* **Attach files** with ``@path``: the file's text goes with the message.
* **Copy, export, retry**: F3 copies the last reply, ``/export`` saves the
  conversation as Markdown, F5 asks the last question again.
* **Dark and light themes** (Ctrl+T or ``/theme``), drawn only from the
  project's seven colours.
* A bell when a long reply finishes, so you can look away while it thinks.

Questions Grandpa must ask before acting ("Delete note 'x'? [y/N]") appear as
a bar with Yes / No buttons, so nothing risky happens without an answer.

The conversation itself is the existing chat engine, run by
:class:`grandpa.frontend.tui.bridge.ChatBridge`. Commands handled here and never sent
to the engine are listed in :data:`LOCAL_COMMANDS`.
"""

from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path
from typing import Iterable

from rich.style import Style
from rich.table import Table
from rich.text import Text
from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.css.query import NoMatches
from textual.widgets import Label, OptionList, Static, TextArea
from textual.widgets.option_list import Option

from grandpa.frontend.tui.bridge import (
    ChatBridge,
    Question,
    UiHooks,
    clean_terminal_text,
)
from grandpa.frontend.tui.console_guard import ConsoleModeGuard
from grandpa.frontend.tui.helpers import (
    Turn,
    copy_text,
    expand_file_mentions,
    export_markdown,
    file_suggestions,
    mention_at_cursor,
)
from grandpa.frontend.tui.themes import (
    THEMES,
    ThemeColors,
    save_settings,
    saved_theme_name,
    textual_theme,
)
from grandpa.frontend.tui.voice import PushToTalk, ReplyVoice

#: Handled by the interface itself; never sent to the chat engine.
LOCAL_COMMANDS: tuple[tuple[str, str], ...] = (
    ("/theme", "Switch dark / light theme (/theme dark, /theme light)"),
    ("/talk", "Speak your message instead of typing (F2)"),
    ("/speak", "Read Grandpa's replies aloud (/speak on, /speak off)"),
    ("/copy", "Copy Grandpa's last reply (F3)"),
    ("/retry", "Ask the last message again (F5)"),
    ("/export", "Save this conversation as a Markdown file"),
    ("/keys", "Keyboard shortcuts (F1)"),
)

#: Kept for callers that imported the old name; built from the registry below.
SLASH_COMMANDS: tuple[tuple[str, str], ...] = ()

LONG_REPLY_SECONDS = 15.0


#: Commands that still work when typed but stay out of the menu: each one
#: repeats another (``/engine`` is ``/model``, ``/config`` is ``/settings``,
#: ``/whoami`` is ``/profile``, ``/quit`` is ``/exit``) or is an internal tool.
MENU_HIDDEN = frozenset({"/quit", "/engine", "/config", "/whoami", "/compact"})


def _registry_commands() -> list[tuple[str, str, tuple[str, ...]]]:
    """``(name, description, subcommands)`` for every working engine command."""
    try:
        from grandpa.frontend.cli.slash_commands import SLASH_COMMANDS as REGISTRY
    except Exception:  # noqa: BLE001
        return []
    found = []
    for command in REGISTRY:
        if (
            not command.implemented
            or command.routing == "help"  # only prints a help page, does nothing
            or command.name in MENU_HIDDEN
        ):
            continue
        found.append((command.name, command.description, tuple(command.subcommands)))
    return found


#: Choices for Grandpa's own commands, shown in the menu's second column.
LOCAL_SUBCOMMANDS: dict[str, tuple[str, ...]] = {
    "/theme": ("/theme dark", "/theme light"),
    "/speak": ("/speak on", "/speak off"),
}


def all_commands() -> list[tuple[str, str, tuple[str, ...]]]:
    """Every command, A to Z: ``(name, description, subcommands)``."""
    local = [
        (name, about, LOCAL_SUBCOMMANDS.get(name, ())) for name, about in LOCAL_COMMANDS
    ]
    commands = {name: (name, about, subs) for name, about, subs in _registry_commands()}
    for item in local:
        commands[item[0]] = item
    return sorted(commands.values(), key=lambda item: item[0])


SLASH_COMMANDS = tuple((name, about) for name, about, _ in all_commands())

_SUBCOMMAND_TYPING = re.compile(r"^(/[\w-]+) (\S*)$")
# "Model changed to Odin Fast (odin-fast:latest)." or the automatic
# switch "... so Odin Fast (odin-fast:latest) is answering."
_MODEL_SWITCH = re.compile(r"(?:Model changed to|so)[^()\n]*\(([\w.:/\-]+)\)")


def matching_commands(text: str) -> list[tuple[str, str]]:
    """Completions for what was typed.

    ``/`` alone lists every command; ``/mem`` narrows it; ``/memory `` (with a
    space) lists that command's subcommands.
    """
    if not text.startswith("/") or "\n" in text:
        return []
    commands = all_commands()
    if " " not in text:
        typed = text.lower()
        return [(name, about) for name, about, _ in commands if name.startswith(typed)]
    match = _SUBCOMMAND_TYPING.match(text)
    if not match:
        return []
    for name, _about, subs in commands:
        if name == match.group(1).lower():
            typed = text.lower()
            return [
                (sub, "")
                for sub in subs
                if sub.lower().startswith(typed)
                and sub != text
                and completion_text(sub) != text
            ]
    return []


def completion_text(choice: str) -> str:
    """What goes in the box for a picked completion: stop before ``<arg>``."""
    if "<" in choice:
        return choice[: choice.index("<")]
    return choice


def sub_label(command: str, sub: str) -> str:
    """``/gmail search <query>`` shown under ``/gmail`` as ``search <query>``."""
    rest = sub[len(command) :].strip() if sub.lower().startswith(command) else sub
    return rest or sub


def menu_for(
    text: str,
) -> tuple[list[tuple[str, str, tuple[str, ...]]], str | None, int]:
    """What the two-column command menu shows for ``text``.

    Returns ``(commands, selected, column)``: the commands in the first
    column, the one to highlight, and which column is active (0 = commands,
    1 = that command's choices). An empty list means no menu.
    """
    if not text.startswith("/") or "\n" in text:
        return [], None, 0
    commands = all_commands()
    if " " not in text:
        typed = text.lower()
        shown = [c for c in commands if c[0].startswith(typed)]
        return shown, (shown[0][0] if shown else None), 0
    match = _SUBCOMMAND_TYPING.match(text)
    if not match:
        return [], None, 0
    name = match.group(1).lower()
    for command in commands:
        if command[0] == name and command[2]:
            if not matching_commands(text):
                return [], None, 0
            return [command], name, 1
    return [], None, 0


class InputHistory:
    """Up/Down through earlier messages, kept between sessions."""

    def __init__(self, path: Path | None, limit: int = 500) -> None:
        self.path = path
        self.limit = limit
        self.items: list[str] = []
        self.index: int | None = None
        if path and path.exists():
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
                self.items = [line.replace("\\n", "\n") for line in lines if line][
                    -limit:
                ]
            except OSError:
                self.items = []

    def add(self, text: str) -> None:
        self.index = None
        if not text.strip() or (self.items and self.items[-1] == text):
            return
        self.items.append(text)
        self.items = self.items[-self.limit :]
        if self.path:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_text(
                    "\n".join(i.replace("\n", "\\n") for i in self.items) + "\n",
                    encoding="utf-8",
                )
            except OSError:
                pass

    def previous(self) -> str | None:
        if not self.items:
            return None
        self.index = (
            len(self.items) - 1 if self.index is None else max(0, self.index - 1)
        )
        return self.items[self.index]

    def next(self) -> str | None:
        if self.index is None:
            return None
        self.index += 1
        if self.index >= len(self.items):
            self.index = None
            return ""
        return self.items[self.index]


class PromptBox(TextArea):
    """The input box: Enter sends, Shift+Enter / Alt+Enter / Ctrl+J add a line."""

    BINDINGS = [
        Binding("enter", "submit", "Send", show=False, priority=True),
        Binding(
            "shift+enter,alt+enter,ctrl+j",
            "newline",
            "New line",
            show=False,
            priority=True,
        ),
    ]

    def action_submit(self) -> None:
        self.app.submit_prompt()  # type: ignore[attr-defined]

    def action_newline(self) -> None:
        self.insert("\n")

    async def _on_key(self, event: events.Key) -> None:
        app = self.app
        handled = False
        if app.slash_visible():  # type: ignore[attr-defined]
            # The command menu: up / down inside a column, right / tab go into
            # a command's choices, left comes back.
            if event.key in {"up", "down"}:
                app.move_slash(-1 if event.key == "up" else 1)  # type: ignore[attr-defined]
                handled = True
            elif event.key in {"right", "tab"}:
                handled = app.menu_inside()  # type: ignore[attr-defined]
                if not handled and event.key == "tab":
                    app.complete_slash()  # type: ignore[attr-defined]
                    handled = True
            elif event.key == "left":
                handled = app.menu_back()  # type: ignore[attr-defined]
        elif event.key == "up" and self.cursor_location[0] == 0:
            app.history_step(-1)  # type: ignore[attr-defined]
            handled = True
        elif (
            event.key == "down"
            and self.cursor_location[0] == self.document.line_count - 1
        ):
            app.history_step(1)  # type: ignore[attr-defined]
            handled = True
        if handled:
            event.prevent_default()
            event.stop()
            return
        await super()._on_key(event)


# --- colours ---------------------------------------------------------------------


def fit_text(text: Text, colors: ThemeColors) -> Text:
    """``text`` with every colour replaced by the nearest one the theme allows."""

    def fit(style) -> Style:
        if isinstance(style, str):
            try:
                style = Style.parse(style)
            except Exception:  # noqa: BLE001 - a theme name Rich can't parse alone
                return Style()
        changes = {}
        if style.color is not None and not style.color.is_default:
            changes["color"] = colors.fit(style.color.get_truecolor().hex)
        if style.bgcolor is not None and not style.bgcolor.is_default:
            changes["bgcolor"] = colors.fit(
                style.bgcolor.get_truecolor().hex, background=True
            )
        return style + Style(**changes) if changes else style

    fitted = Text(text.plain, style=fit(text.style) if text.style else "", end="")
    for span in text.spans:
        fitted.stylize(fit(span.style), span.start, span.end)
    return fitted


# --- highlights ------------------------------------------------------------------------

#: What each kind of highlight is drawn in (a key of ``ThemeColors.accents``).
HIGHLIGHT_ROLES = {
    "marker": "purple",  # 1.  2)  -  •
    "label": "blue",  # Model: ...   Status: ...
    "good": "green",  # a tick, done, connected, active
    "bad": "red",  # a cross, failed, error, not installed
    "link": "blue",
    "code": "green",  # `inline code`
}

_HIGHLIGHTS: tuple[tuple[str, re.Pattern[str], int], ...] = (
    ("marker", re.compile(r"^[ \t]*(\d{1,3}[.)]|[-•*▪●○◦])(?=[ \t])", re.M), 1),
    (
        "label",
        re.compile(
            r"^[ \t]*(?:\d{1,3}[.)][ \t]+|[-•*][ \t]+)?([A-Z][\w /()'-]{0,28}):(?=[ \t])",
            re.M,
        ),
        1,
    ),
    ("code", re.compile(r"`([^`\n]+)`"), 0),
    ("link", re.compile(r"https?://[^\s)>\]]+"), 0),
    (
        "good",
        re.compile(
            "\u2713|\u2714|"
            r"\b(?:done|ok|OK|connected|Connected|active|Active|ready|Ready|"
            r"installed|Installed|enabled|Enabled|success|passed)\b"
        ),
        0,
    ),
    (
        "bad",
        re.compile(
            "\u2717|\u2718|"
            r"\b(?:failed|Failed|error|Error|not installed|not available|"
            r"not connected|disabled|Disabled|blocked|Blocked)\b"
        ),
        0,
    ),
)


def highlight_reply(text: Text, colors: ThemeColors) -> Text:
    """Colour the parts of a reply worth spotting, one colour per kind.

    Only plain stretches are coloured: anything the engine already styled
    (markdown headings, code blocks) keeps its own colour.
    """
    if not colors.accents:
        return text
    styled = [
        (span.start, span.end)
        for span in text.spans
        if not isinstance(span.style, str)
        and span.style.color is not None
        and span.style.color.get_truecolor().hex != _hex(colors.grandpa)
        and span.style.color.get_truecolor().hex != _hex(colors.text)
    ]

    def free(start: int, end: int) -> bool:
        return not any(a < end and start < b for a, b in styled)

    plain = text.plain
    for role, pattern, group in _HIGHLIGHTS:
        colour = colors.accents[HIGHLIGHT_ROLES[role]]
        style = Style(
            color=colour, bold=role in {"marker", "label"}, underline=role == "link"
        )
        for match in pattern.finditer(plain):
            start, end = match.span(group)
            if start < end and free(start, end):
                text.stylize(style, start, end)
                styled.append((start, end))
    return text


def _hex(colour: str) -> str:
    return colour.lower()


# --- conversation widgets ----------------------------------------------------------


class Message(Static):
    """Base for one entry in the conversation.

    A message with a title line (name and time) is laid out here: the body is
    wrapped to the width and justified, so every full line ends at the same
    column, and the title keeps its own spacing.
    """

    _layout: Text | None = None
    _wrapped: tuple[int, Text] | None = None

    def repaint(self, colors: ThemeColors) -> None:  # pragma: no cover - overridden
        raise NotImplementedError

    def show(self, title: Text, body: Text) -> None:
        text = Text()
        text.append_text(title)
        text.append("\n")
        text.append_text(body)
        self._layout = text
        self._wrapped = None
        self.refresh(layout=True)

    def _lines(self, width: int) -> Text:
        if self._wrapped is not None and self._wrapped[0] == width:
            return self._wrapped[1]
        assert self._layout is not None
        lines = self._layout.wrap(self.app.console, width, justify="full")
        joined = Text("\n").join(lines)
        joined.no_wrap = True
        self._wrapped = (width, joined)
        return joined

    def render(self):
        if self._layout is None:
            return super().render()
        width = self.content_size.width
        return self._lines(width) if width > 0 else self._layout

    def get_content_height(self, container, viewport, width: int) -> int:
        if self._layout is None or width <= 0:
            return super().get_content_height(container, viewport, width)
        return len(self._lines(width).plain.split("\n"))


def user_label() -> str:
    """The user's name as the profile has it: "Mr. Hari Hara Sudhan".

    Read each time (the config is cached), so a /profile edit shows at once.
    "You" until a name is set.
    """
    try:
        from grandpa.core.config import load_config
        from grandpa.frontend.cli.theme import DEFAULT_USERNAME, resolve_display_name

        name = resolve_display_name(load_config())
    except Exception:  # noqa: BLE001 - a label must never break sending
        return "You"
    return "You" if not name or name == DEFAULT_USERNAME else name


class UserMessage(Message):
    """What the user sent, in the user colour."""

    def __init__(
        self,
        text: str,
        at: datetime,
        attached: Iterable[str] = (),
        label: str = "You",
    ) -> None:
        super().__init__("", classes="msg user")
        self.text = text
        self.at = at
        self.attached = list(attached)
        self.label = label or "You"

    def repaint(self, colors: ThemeColors) -> None:
        title = Text()
        title.append(self.label, style=Style(color=colors.user, bold=True))
        title.append(f"  {self.at:%H:%M}", style=colors.muted)
        body = Text(self.text, style=colors.text)
        for name in self.attached:
            body.append(f"\n+ {name}", style=colors.muted)
        self.show(title, body)


class OutputBlock(Message):
    """What the chat engine printed: a Grandpa reply, or startup/system text."""

    def __init__(self, role: str = "system") -> None:
        super().__init__("", classes=f"msg block {role}")
        self.role = role
        self.raw = ""
        self.at = datetime.now()
        self.seconds: float | None = None
        self._colors: ThemeColors | None = None

    def feed(self, text: str) -> None:
        self.raw += text
        if self._colors is not None:
            self.repaint(self._colors)

    def plain(self) -> str:
        cleaned = clean_terminal_text(self.raw)
        lines = [line.rstrip() for line in Text.from_ansi(cleaned).plain.split("\n")]
        return "\n".join(lines).strip("\n")

    def repaint(self, colors: ThemeColors) -> None:
        self._colors = colors
        base = colors.text
        cleaned = clean_terminal_text(self.raw).rstrip("\n").lstrip("\n")
        body = Text.from_ansi(cleaned, style=base)
        body = fit_text(body, colors)
        if self.role == "grandpa":
            body = highlight_reply(body, colors)
        body.rstrip()
        if self.role != "grandpa":
            self.update(body)
            return
        title = Text()
        title.append("Grandpa", style=Style(color=colors.grandpa, bold=True))
        if self.seconds is not None:
            title.append(
                f"  {self.seconds:.1f}s  ·  {self.at:%H:%M}", style=colors.muted
            )
        else:
            title.append(f"  {self.at:%H:%M}", style=colors.muted)
        self.show(title, body)


_STEP_WORDS = (
    ("web_search", "searching the web"),
    ("browser", "using the browser"),
    ("datetime", "checking the time"),
    ("weather", "checking the weather"),
    ("volume", "changing the volume"),
    ("brightness", "changing the brightness"),
    ("app_", "working with apps"),
    ("file", "looking at files"),
    ("folder", "looking at folders"),
    ("screen", "reading the screen"),
    ("reminder", "setting the reminder"),
    ("note", "working on notes"),
    ("memory", "checking what I remember"),
    ("gmail", "checking Gmail"),
    ("calendar", "checking the calendar"),
)

# "✓ web_search" / "✗ app_open  blocked" lines printed by chat's tool loop.
_ACTION_LINE = re.compile(r"^\s*([\u2713\u2717])\s+([a-z][a-z0-9_]*)", re.MULTILINE)


def step_words(action: str) -> str:
    """What Grandpa is doing, in plain words, for an action name."""
    for fragment, words in _STEP_WORDS:
        if fragment in action:
            return words
    return action.replace("_", " ")


_ACTION_FULL = re.compile(r"^\s*([\u2713\u2717])\s+([a-z][a-z0-9_]*)(?:\s+(.*))?$")


class ActionRow(Static):
    """One finished action. An empty circle winds away and the tick (or
    cross) draws in its place, in the spirit of the "circle to checkmark"
    checkbox by WhiteNervosa (Uiverse, MIT), redrawn with text."""

    FRAMES = ("\u25cb", "\u25d4", "\u25d1", "\u25d5", "\u25cf")

    def __init__(self, action: str, ok: bool, reason: str = "") -> None:
        super().__init__("", classes="action")
        self.action = action
        self.ok = ok
        self.reason = reason
        self.frame = 0
        self._colors: ThemeColors | None = None

    def on_mount(self) -> None:
        self._timer = self.set_interval(0.07, self._step)

    def _step(self) -> None:
        self.frame += 1
        if self.frame > len(self.FRAMES):
            self._timer.stop()
        if self._colors is not None:
            self.repaint(self._colors)

    def repaint(self, colors: ThemeColors) -> None:
        self._colors = colors
        text = Text()
        if self.frame < len(self.FRAMES):
            text.append(self.FRAMES[self.frame] + " ", style=colors.muted)
        elif self.ok:
            text.append("\u2713 ", style=Style(color=colors.success, bold=True))
        else:
            text.append("\u2717 ", style=Style(color=colors.error, bold=True))
        text.append(self.action, style=colors.text)
        if self.reason and self.frame >= len(self.FRAMES):
            text.append(f"  {self.reason}", style=colors.error)
        self.update(text)


#: The Grandpa wordmark on the empty start screen.
WORDMARK = """\
 ██████╗ ██████╗  █████╗ ███╗   ██╗██████╗ ██████╗  █████╗
██╔════╝ ██╔══██╗██╔══██╗████╗  ██║██╔══██╗██╔══██╗██╔══██╗
██║  ███╗██████╔╝███████║██╔██╗ ██║██║  ██║██████╔╝███████║
██║   ██║██╔══██╗██╔══██║██║╚██╗██║██║  ██║██╔═══╝ ██╔══██║
╚██████╔╝██║  ██║██║  ██║██║ ╚████║██████╔╝██║     ██║  ██║
 ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝╚═════╝ ╚═╝     ╚═╝  ╚═╝"""


def model_label(tag: str) -> str:
    """How a model is named on screen: the current name, without ``:latest``."""
    try:
        from grandpa.ai.intelligence.grandpa_models import canonical_model_tag

        tag = canonical_model_tag(tag) or tag
    except Exception:  # noqa: BLE001
        pass
    return tag.removesuffix(":latest")


class Welcome(Static):
    """The start screen, in the middle of the window: the wordmark, the user's
    name (or the question for it, the first time) and one line on how to
    begin. It goes away when the first message is sent."""

    asking_name = False

    def repaint(self, colors: ThemeColors) -> None:
        art = Text(justify="center")
        lines = WORDMARK.split("\n")
        width = max(len(line) for line in lines)
        start, end = colors.user, colors.grandpa
        for row, line in enumerate(lines):
            for col, char in enumerate(line.ljust(width)):
                art.append(char, style=_mix(start, end, col / max(1, width - 1)))
            if row < len(lines) - 1:
                art.append("\n")
        art.append("\n\n")
        name = user_label()
        if name == "You" and getattr(self.app, "ask_for_name", False):
            self.asking_name = True
            art.append("Welcome. What should I call you?", style=colors.text)
            art.append("\n")
            art.append("Type your name below and press Enter", style=colors.muted)
        else:
            self.asking_name = False
            art.append(f"Welcome, {name}", style=Style(color=colors.user, bold=True))
            art.append("\n")
            art.append(
                "Ask anything  ·  / commands  ·  @ attach a file  ·  F2 talk",
                style=colors.muted,
            )
        self.update(art)


def _mix(start: str, end: str, amount: float) -> str:
    """The colour ``amount`` of the way from ``start`` to ``end`` (hex)."""
    a = [int(start[i : i + 2], 16) for i in (1, 3, 5)]
    b = [int(end[i : i + 2], 16) for i in (1, 3, 5)]
    mixed = [round(x + (y - x) * amount) for x, y in zip(a, b, strict=True)]
    return "#" + "".join(f"{v:02x}" for v in mixed)


_ANSWER_HINT = re.compile(r"\s*[\[(](?:y/n|y/N|Y/n|yes/no)[\])]\s*:?\s*$", re.I)


def clean_question(prompt: str) -> str:
    """The question without the typed-answer hints the choices replace:
    "Confirm: delete note 'x'? (high risk) [y/N]" -> "Delete note 'x'? (high risk)"."""
    text = _ANSWER_HINT.sub("", prompt.strip())
    text = re.sub(r"^(confirm|question)\s*:\s*", "", text, flags=re.I).strip()
    return text[:1].upper() + text[1:]


class Picker(Static, can_focus=True):
    """A question with fixed answers, in the terminal-prompt style:

        ? Delete notes.txt?
          › Yes     No

    Yes/No sits on one line (left / right to switch, Y or N to answer); a
    longer list of options stands one per line (up / down). Enter answers.
    Layout after termcn's Confirm (Aniket Pawar, MIT), drawn here in Textual.
    """

    class Picked(events.Message):
        def __init__(self, index: int) -> None:
            super().__init__()
            self.index = index

    BINDINGS = [
        Binding("left,up", "move(-1)", show=False),
        Binding("right,down", "move(1)", show=False),
        Binding("enter", "pick", show=False),
    ]

    def __init__(self, **kwargs) -> None:
        super().__init__("", **kwargs)
        self.prompt = ""
        self.options: list[str] = []
        self.index = 0
        self.inline = True
        self.danger = False
        self._colors: ThemeColors | None = None

    def ask(
        self,
        prompt: str,
        options: list[str],
        *,
        inline: bool,
        default: int = 0,
        danger: bool = False,
    ) -> None:
        self.prompt, self.options, self.inline = prompt, list(options), inline
        self.index, self.danger = default, danger
        self._paint()

    def repaint(self, colors: ThemeColors) -> None:
        self._colors = colors
        self._paint()

    def _paint(self) -> None:
        colors = self._colors
        if colors is None:
            return
        text = Text()
        text.append("? ", style=Style(color=colors.brand, bold=True))
        text.append(
            clean_question(self.prompt), style=Style(color=colors.text, bold=True)
        )
        text.append("\n")
        for i, option in enumerate(self.options):
            chosen = i == self.index
            if not self.inline:
                text.append("\n" if i else "")
            elif i:
                text.append("   ")
            if chosen:
                yes = self.inline and i == 0
                colour = colors.error if yes and self.danger else colors.brand
                text.append(f"  › {option}", style=Style(color=colour, bold=True))
            else:
                text.append(f"    {option}", style=colors.muted)
        self.update(text)

    def action_move(self, step: int) -> None:
        if self.options:
            self.index = (self.index + step) % len(self.options)
            self._paint()

    def action_pick(self) -> None:
        if self.options:
            self.post_message(self.Picked(self.index))


class WorkingCard(Static):
    """Shown while Grandpa works on a message: what it has done so far and
    what it is doing now, in plain words, the way the tool loop reports it
    ("Reading your message", "Searching the web for ..."), with a spinner
    on the current step and the seconds so far."""

    FRAMES = "\u280b\u2819\u2839\u2838\u283c\u2834\u2826\u2827\u2807\u280f"
    SHOWN = 4

    def __init__(self) -> None:
        super().__init__("", classes="working")
        self.started = time.monotonic()
        self.frame = 0
        self.step = "Thinking"
        self.past: list[str] = []
        self.done = 0

    def status(self, line: str) -> None:
        """A new stage of the turn; the previous one counts as done."""
        line = line.strip()
        if not line or line == self.step:
            return
        if self.step != "Thinking":
            self.past.append(self.step)
        self.step = line

    def advance(self, action: str) -> None:
        """An action finished (from its tick / cross line)."""
        self.done += 1

    def repaint(self, colors: ThemeColors) -> None:
        self.frame = (self.frame + 1) % len(self.FRAMES)
        text = Text()
        for line in self.past[-self.SHOWN :]:
            text.append("\u2713 ", style=colors.success)
            text.append(f"{line}\n", style=colors.muted)
        text.append(
            f"{self.FRAMES[self.frame]} ", style=Style(color=colors.thinking, bold=True)
        )
        text.append(self.step, style=colors.text)
        text.append(f"   {int(time.monotonic() - self.started)}s", style=colors.muted)
        self.update(text)


HELP_TEXT = (
    ("Enter", "send"),
    ("Shift+Enter / Alt+Enter", "new line"),
    ("↑ / ↓", "earlier messages"),
    ("/", "commands  (/memory then space: its subcommands)"),
    ("@file", "attach a text file to the message"),
    ("F2", "talk: speak instead of typing"),
    ("F3", "copy Grandpa's last reply"),
    ("F4", "read replies aloud on / off"),
    ("F5", "ask the last message again"),
    ("F6", "switch model (your Grandpa models)"),
    ("Ctrl+T", "dark / light theme"),
    ("PgUp / PgDn", "scroll the conversation"),
    ("Esc / Ctrl+C", "cancel the reply, or answer No"),
    ("Ctrl+L", "clear the screen"),
    ("Ctrl+D", "quit"),
)


class GrandpaApp(App):
    """The full-screen Grandpa terminal app."""

    #: The start screen asks for the user's name when none is saved yet.
    ask_for_name = True

    TITLE = "Grandpa"
    ENABLE_COMMAND_PALETTE = False
    CSS = """
    Screen { background: $background; }
    #header { height: 1; padding: 0 2; }
    #log { padding: 0 1; scrollbar-size-vertical: 1; }
    #log.empty { align: center middle; }
    .msg { margin: 0 0 1 0; padding: 0 0 0 1; }
    .msg.user { border-left: outer $secondary; }
    .msg.grandpa { border-left: outer $accent; }
    .msg.system { padding: 0; }
    .working { height: auto; margin: 0 0 1 0; padding: 0 0 0 1;
               border-left: outer $border; }
    .action { height: 1; padding: 0 0 0 1; }
    #help { display: none; height: auto; margin: 0 1; padding: 0 1;
            border: round $primary; background: $surface; }
    #help.visible { display: block; }
    #question { display: none; height: auto; padding: 0 1; margin: 0 1;
                border: round $warning; border-title-color: $warning;
                border-title-style: bold; background: $surface; }
    #question.visible { display: block; }
    #question-text { width: 1fr; color: $warning; padding: 1 0 0 0; }
    #picker { display: none; height: auto; margin: 0 1 1 1; padding: 0 0 0 1;
              border-left: outer $secondary; }
    #picker.visible { display: block; }
    #welcome { width: 1fr; height: auto; text-align: center; }
    #menu { display: none; height: auto; max-height: 16; margin: 0 1; }
    #menu.visible { display: block; }
    #menu OptionList { height: auto; max-height: 16; background: $surface;
                       border: round $border; border-title-color: $text-muted; }
    #menu OptionList.active { border: round $secondary;
                              border-title-color: $secondary; }
    #slash { width: 3fr; }
    #slash-sub { display: none; width: 2fr; margin: 0 0 0 1; }
    #slash-sub.visible { display: block; }
    #prompt { height: auto; min-height: 1; max-height: 10; margin: 0 1 1 1;
              padding: 0 1; border: none; border-left: outer $border;
              background: $surface; color: $foreground; }
    #prompt:focus { border-left: outer $secondary; }
    #prompt .text-area--cursor-line { background: transparent; }
    #status { height: 1; padding: 0 2; }
    #status.idle { display: none; }
    """
    BINDINGS = [
        Binding("ctrl+c,escape", "cancel", "Cancel reply", show=False, priority=True),
        Binding("ctrl+d", "quit_grandpa", "Quit", show=False, priority=True),
        Binding("ctrl+l", "clear_screen", "Clear screen", show=False),
        Binding("ctrl+t", "toggle_theme", "Theme", show=False, priority=True),
        Binding("f1", "toggle_help", "Keys", show=False, priority=True),
        Binding("f2,ctrl+space", "talk", "Talk", show=False, priority=True),
        Binding("f3", "copy_reply", "Copy reply", show=False, priority=True),
        Binding("f4", "toggle_speak", "Read aloud", show=False, priority=True),
        Binding("f5", "retry", "Retry", show=False, priority=True),
        Binding("f6", "pick_model", "Model", show=False, priority=True),
        Binding("pageup", "scroll_log(-1)", show=False, priority=True),
        Binding("pagedown", "scroll_log(1)", show=False, priority=True),
        Binding("y", "answer_yes", show=False),
        Binding("n", "answer_no", show=False),
    ]

    def __init__(
        self,
        *,
        chat_args: Iterable[str] = (),
        bridge: ChatBridge | None = None,
        theme_name: str | None = None,
    ):
        super().__init__()
        self._chat_args = list(chat_args)
        self.bridge = bridge
        self._block: OutputBlock | None = None
        self._live: OutputBlock | None = None  # a reply being written
        self._card: WorkingCard | None = None  # "Grandpa is working" while busy
        self._queued: str | None = None  # typed while Grandpa was busy
        self._question: Question | None = None
        self._busy_since: float | None = None
        self._spinner = 0
        self._exit_code = 0
        self._stopped = False
        self._closing = False  # set while the window closes; see call_from_thread
        self._notice: tuple[str, str, float] | None = None  # text, role, until
        self._level = 0.0
        self.turns: list[Turn] = []
        self.last_sent: str | None = None
        self.history = InputHistory(self._history_path())
        for colors in THEMES.values():
            self.register_theme(textual_theme(colors))
        self.palette = THEMES[theme_name or saved_theme_name()]
        self.theme = f"grandpa-{self.palette.name}"
        self.talk = PushToTalk(
            on_text=lambda t: self.call_from_thread(self._on_heard, t),
            on_error=lambda m: self.call_from_thread(self.notify_status, m, "error"),
            on_level=self._set_level,
        )
        self.reply_voice = ReplyVoice(
            on_error=lambda m: self.call_from_thread(self.notify_status, m, "error")
        )

    # --- layout ----------------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Static("", id="header")
        with VerticalScroll(id="log", classes="empty"):
            yield Welcome(id="welcome")
        yield Static("", id="help")
        with Horizontal(id="question"):
            yield Label("", id="question-text")
        yield Picker(id="picker")
        with Horizontal(id="menu"):
            yield OptionList(id="slash")
            yield OptionList(id="slash-sub")
        yield PromptBox(
            id="prompt", soft_wrap=True, show_line_numbers=False, tab_behavior="focus"
        )
        yield Static("", id="status")

    def on_mount(self) -> None:
        prompt = self.query_one("#prompt", PromptBox)
        prompt.placeholder = "Ask Grandpa anything..."
        prompt.focus()
        self._paint_chrome()
        self.set_interval(0.12, self._tick)
        # Windows: if anything resets the console input mode, put it back, or
        # the classic Command Prompt starts echoing mouse reports as text.
        self._console_guard = ConsoleModeGuard()
        self._console_guard.capture()
        if self._console_guard.active:
            self.set_interval(0.2, self._console_guard.check)
        if self.bridge is None:
            width = max(60, self.size.width - 6)
            hooks = UiHooks(
                output=lambda text: self.call_from_thread(self._on_output, text),
                ready_for_input=lambda p: self.call_from_thread(self._on_ready, p),
                ask=lambda q: self.call_from_thread(self._on_question, q),
                finished=lambda code: self.call_from_thread(self._on_finished, code),
                turn=lambda role: self.call_from_thread(self._on_turn, role),
                stream=lambda text: self.call_from_thread(self._on_stream, text),
                status=lambda line: self.call_from_thread(self._on_status, line),
            )
            self.bridge = ChatBridge(hooks, width=width, chat_args=self._chat_args)
        self._busy_since = time.monotonic()
        self.bridge.start()

    def call_from_thread(self, callback, *args, **kwargs):  # type: ignore[override]
        """Like Textual's, but a message that arrives after the window closed is dropped.

        The chat runs on its own thread and can still be printing (a last line,
        "Goodbye") while the window shuts. Textual raises for that, and would
        block on a closing loop; there is nobody left to show it to.
        """
        if self._closing or not self.is_running:
            return None
        return super().call_from_thread(callback, *args, **kwargs)

    def on_unmount(self) -> None:
        """Stop the chat thread, so it puts back what it patched in the chat command.

        Without this, a window closed mid-conversation leaves the chat thread
        waiting for input, with the chat command still wired to this window:
        a later plain ``grandpa chat`` in the same process would print into a
        window that is gone.
        """
        self._closing = True
        bridge = self.bridge
        if bridge is not None and getattr(bridge, "alive", False):
            bridge.quit()
            join = getattr(bridge, "join", None)
            if join is not None:
                join(timeout=2.0)

    def on_key(self, event: events.Key) -> None:
        """Typing while the chat log has focus goes to the input box."""
        prompt = self.query_one("#prompt", PromptBox)
        if self.focused is prompt or prompt.disabled or not event.is_printable:
            return
        if not self.query_one("#question").has_class("visible") and event.character:
            prompt.focus()
            prompt.insert(event.character)
            event.stop()

    # --- what the chat engine sends -----------------------------------------------

    def _mount_message(self, widget: Message) -> None:
        log = self.query_one("#log", VerticalScroll)
        if (
            isinstance(widget, (UserMessage, OutputBlock))
            and getattr(widget, "role", "grandpa") != "system"
        ):
            for welcome in log.query(Welcome):
                welcome.remove()  # the conversation has started
                log.remove_class("empty")
                self.call_after_refresh(self._paint_chrome)
        widget.repaint(self.palette)
        log.mount(widget)
        if self._card is not None and self._card.parent is log:
            log.move_child(self._card, after=widget)  # the card stays last
        log.scroll_end(animate=False)

    def _show_card(self) -> None:
        self._hide_card()
        log = self.query_one("#log", VerticalScroll)
        self._card = WorkingCard()
        self._card.repaint(self.palette)
        log.mount(self._card)
        log.scroll_end(animate=False)

    def _hide_card(self) -> None:
        if self._card is not None:
            self._card.remove()
            self._card = None

    def _on_stream(self, text: str) -> None:
        """The reply's words while the model writes them (tool-loop replies).

        Shown in a live block that the finished reply replaces; "" means it
        was a tool call after all, so the block goes.
        """
        if not text:
            self._drop_live()
            return
        if self._live is None:
            self._live = OutputBlock("grandpa")
            self._mount_message(self._live)
            self._on_status("Writing the reply")
        self._live.feed(text)
        self.query_one("#log", VerticalScroll).scroll_end(animate=False)

    def _drop_live(self) -> None:
        if self._live is not None:
            self._live.remove()
            self._live = None

    _quiet = False

    def _on_turn(self, role: str) -> None:
        if self._quiet:
            return
        if role == "grandpa":
            self._drop_live()
        if role == "user":
            self._block = None
            return
        if self._block is not None and self._block.role == "grandpa":
            return  # one reply printed in several parts
        self._block = OutputBlock("grandpa")
        self._mount_message(self._block)
        self._on_status("Writing the reply")

    def _on_output(self, text: str) -> None:
        if self._quiet:
            switched = _MODEL_SWITCH.search(clean_terminal_text(text))
            if switched:
                self._model_cache = switched.group(1)
                self._paint_chrome()
                self.notify_status(
                    f"Now using {model_label(switched.group(1))}", "success"
                )
            return
        if self._show_actions(text):
            return
        if self._block is None:
            if not clean_terminal_text(text).strip():
                return  # blank lines between turns: the layout spaces turns itself
            self._block = OutputBlock("system")
            self._mount_message(self._block)
        self._block.feed(text)
        if self._card is not None:
            for found in _ACTION_LINE.finditer(clean_terminal_text(text)):
                self._card.advance(found.group(2))
        switched = _MODEL_SWITCH.search(clean_terminal_text(text))
        if switched:
            self._model_cache = switched.group(1)
            self._paint_chrome()
        self.query_one("#log", VerticalScroll).scroll_end(animate=False)

    def _on_status(self, line: str) -> None:
        if self._card is not None:
            self._card.status(line)
            self._card.repaint(self.palette)

    def _show_actions(self, text: str) -> bool:
        """Tick / cross lines from the tool loop become their own animated
        rows (no box). False when the text is anything else."""
        lines = [ln for ln in clean_terminal_text(text).splitlines() if ln.strip()]
        found = [_ACTION_FULL.match(ln) for ln in lines]
        if not lines or not all(found):
            return False
        log = self.query_one("#log", VerticalScroll)
        for match in found:
            row = ActionRow(
                match.group(2), match.group(1) == "\u2713", match.group(3) or ""
            )
            row.repaint(self.palette)
            log.mount(row)
            if self._card is not None:
                self._card.advance(match.group(2))
                if self._card.parent is log:
                    log.move_child(self._card, after=row)
        log.scroll_end(animate=False)
        return True

    def _on_ready(self, _prompt: str) -> None:
        self._quiet = False
        took = (
            time.monotonic() - self._busy_since
            if self._busy_since is not None
            else None
        )
        block = self._block
        if block is not None and block.role == "grandpa":
            if took is not None and self.last_sent is not None:
                block.seconds = took
                block.repaint(self.palette)
            reply = block.plain()
            if reply:
                self.turns.append(Turn("grandpa", reply, block.at))
                self.reply_voice.say(reply)
            if took is not None and took >= LONG_REPLY_SECONDS:
                self.bell()
        self._drop_live()
        self._hide_card()
        self._busy_since = None
        self._block = None  # the next turn starts a new block
        self._update_status()
        if self._queued is not None and self._question is None and not self._stopped:
            queued, self._queued = self._queued, None
            self.send_message(queued)

    def _on_question(self, question: Question) -> None:
        self._question = question
        self._busy_since = None
        self._hide_card()
        if question.kind == "choose" or question.yes_no:
            picker = self.query_one("#picker", Picker)
            if question.yes_no:
                # No is the default: Enter alone never approves a risky action.
                picker.ask(
                    question.prompt or "Go ahead?",
                    ["Yes", "No"],
                    inline=True,
                    default=1,
                    danger=True,
                )
            else:
                picker.ask(
                    question.prompt or "Pick one",
                    [str(o) for o in question.options],
                    inline=False,
                )
            picker.repaint(self.palette)
            picker.add_class("visible")
            picker.focus()
            self.query_one("#log", VerticalScroll).scroll_end(animate=False)
        else:
            bar = self.query_one("#question", Horizontal)
            bar.border_title = "Confirm" if question.yes_no else "Grandpa asks"
            self.query_one("#question-text", Label).update(
                question.prompt or "Grandpa asks:"
            )
            bar.add_class("visible")
            self.query_one("#prompt", PromptBox).focus()
        self._update_status()

    def _on_finished(self, code: int) -> None:
        """The chat ended. A normal goodbye closes the app; a failure stays on
        screen, because closing would hide the reason (the old silent exit)."""
        self._exit_code = code
        self._busy_since = None
        self._hide_card()
        if code == 0:
            self.exit(code)
            return
        self._block = None
        self._on_output(
            "\n\x1b[31mGrandpa stopped. The reason is above.\x1b[0m\n"
            "Fix it, then start again with \x1b[1mgrandpa\x1b[0m. "
            "Press Ctrl+D (or Ctrl+C) to close.\n"
        )
        self.query_one("#prompt", PromptBox).disabled = True
        self._stopped = True
        self._update_status()

    # --- sending -----------------------------------------------------------------------

    def submit_prompt(self) -> None:
        prompt = self.query_one("#prompt", PromptBox)
        if self.slash_visible() and not self.menu_enter():
            return  # went into a command, or filled in a file / an argument
        text = prompt.text.rstrip()
        if self._question is not None and self._question.kind == "input":
            self._answer(text)
            prompt.clear()
            return
        if not text:
            return
        welcome = next(iter(self.query(Welcome)), None)
        if welcome is not None and welcome.asking_name and not text.startswith("/"):
            prompt.clear()
            self._save_name(text)
            return
        if self._run_local_command(text):
            prompt.clear()
            self.history.add(text)
            return
        if self.bridge is None:
            return
        if self._busy_since is not None:
            # Typed while Grandpa works: it goes next, instead of being lost.
            if self._queued is not None:
                self.notify_status(
                    "One message is already waiting; Esc cancels the reply.", "error"
                )
                return
            self._queued = text
            prompt.clear()
            self.history.add(text)
            self.notify_status(
                "Queued: it goes as soon as Grandpa finishes.", "info", 6.0
            )
            return
        prompt.clear()
        self.history.add(text)
        self.send_message(text)

    def _save_name(self, text: str) -> None:
        """First start: the name typed on the welcome screen, then the title
        ("Mr." and so on) picked from a list. Saved to the profile."""
        from grandpa.database.profile import (
            PREFERRED_TITLES,
            atomic_update_profile,
            config_path,
            validate_username,
        )

        try:
            name = validate_username(text)
        except ValueError as exc:
            self.notify_status(str(exc), "error", 6.0)
            return
        titles = [t or "No title" for t in PREFERRED_TITLES]

        def done(picked: str | None) -> None:
            title = "" if picked in (None, "No title") else picked
            try:
                atomic_update_profile(config_path(), username=name, title=title)
                from grandpa.core.config import load_config

                load_config.cache_clear()
            except Exception as exc:  # noqa: BLE001
                self.notify_status(f"Could not save the name: {exc}", "error", 8.0)
            self._busy_since = None  # answering this never started a reply
            self._paint_chrome()

        self._question = Question(
            kind="choose", prompt=f"How should I address you, {name}?", options=titles
        )
        self._question.answer = lambda value: done(value)  # type: ignore[method-assign]
        self._on_question(self._question)
        self._busy_since = None

    def send_message(self, text: str) -> None:
        """Show the message, attach any @files, and hand it to the engine."""
        message, attached, notes = expand_file_mentions(text)
        self._block = None
        # Switching the model is not part of the conversation: the picker
        # opens, the top corner changes, nothing is written in the chat.
        self._quiet = text.strip().lower().split()[:1] == ["/model"]
        if not self._quiet:
            self._mount_message(
                UserMessage(text, datetime.now(), attached, label=user_label())
            )
        for note in notes:
            self.notify_status(note, "error")
        self.turns.append(Turn("user", text, datetime.now()))
        self.last_sent = text
        if text.strip().lower() in {"/clear", "/new"}:
            self.action_clear_screen()
        self._busy_since = time.monotonic()
        self._show_card()
        self.bridge.send(message)  # type: ignore[union-attr]
        self._update_status()

    def _run_local_command(self, text: str) -> bool:
        parts = text.strip().split()
        if not parts:
            return False
        name, args = parts[0].lower(), [a.lower() for a in parts[1:]]
        if name == "/theme":
            if args and args[0] in THEMES:
                self.set_theme(args[0])
            else:
                self.action_toggle_theme()
            return True
        if name == "/talk":
            self.action_talk()
            return True
        if name == "/speak":
            if args and args[0] in {"on", "off"}:
                self.set_speak(args[0] == "on")
            else:
                self.action_toggle_speak()
            return True
        if name == "/copy":
            self.action_copy_reply()
            return True
        if name == "/retry":
            self.action_retry()
            return True
        if name == "/export":
            self.export_conversation()
            return True
        if name in {"/keys", "/shortcuts"}:
            self.action_toggle_help()
            return True
        return False

    def _answer(self, value: str | None) -> None:
        question = self._question
        if question is None:
            return
        self._question = None
        self.query_one("#question", Horizontal).remove_class("visible")
        self.query_one("#picker", Picker).remove_class("visible")
        self.query_one("#prompt", PromptBox).focus()
        self._busy_since = time.monotonic()
        question.answer(value)
        self._update_status()

    def on_picker_picked(self, event: Picker.Picked) -> None:
        question = self._question
        if question is None:
            return
        if question.yes_no:
            self._answer("y" if event.index == 0 else "n")
        else:
            self._answer(question.options[event.index])

    def action_answer_yes(self) -> None:
        if self._question is not None and self._question.yes_no:
            self._answer("y")

    def action_answer_no(self) -> None:
        if self._question is not None and self._question.yes_no:
            self._answer("n")

    # --- completions -------------------------------------------------------------------

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id in {"slash", "slash-sub"}:
            self._menu_col = 0 if event.option_list.id == "slash" else 1
            event.option_list.highlighted = event.option_index
            if self.menu_enter():
                self.submit_prompt()

    def on_option_list_option_highlighted(
        self, event: OptionList.OptionHighlighted
    ) -> None:
        if event.option_list.id == "slash" and self._menu_col == 0:
            self._paint_subs(event.option.id)

    def _completions(self, text: str) -> list[tuple[str, str]]:
        found = matching_commands(text)
        if found:
            return found
        if text.startswith("/"):
            return []
        partial = mention_at_cursor(text)
        if partial is None:
            return []
        return [("@" + path, "") for path in file_suggestions(partial)]

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if event.text_area.id != "prompt":
            return
        self._paint_menu(event.text_area.text)

    # --- the command menu: commands on the left, the picked one's choices on
    # the right; arrows move, right / enter go inside, left comes back.

    _menu_col = 0
    _menu_return: str | None = None
    _menu_subs: dict[str, tuple[str, ...]] = {}

    def _paint_menu(self, text: str) -> None:
        menu = self.query_one("#menu", Horizontal)
        slash = self.query_one("#slash", OptionList)
        commands, selected, column = menu_for(text)
        colors = self.palette
        slash.clear_options()
        if commands:
            self._menu_subs = {name: subs for name, _a, subs in commands}
            width = max(len(name) for name, _a, _s in commands) + 3
            options = []
            for name, about, subs in commands:
                label = Text(name.ljust(width), style=Style(color=colors.brand))
                label.append(about, style=colors.muted)
                if subs:
                    label.append("  ›", style=colors.muted)
                options.append(Option(label, id=name))
            slash.add_options(options)
            slash.border_title = "Commands"
            names = [name for name, _a, _s in commands]
            back, self._menu_return = self._menu_return, None
            slash.highlighted = names.index(back) if back in names else 0
            if column == 0:
                selected = names[slash.highlighted]
            self._menu_col = column
            self._paint_subs(selected, typed=text if column == 1 else "")
        else:
            found = self._completions(text) if not text.startswith("/") else []
            if not found:
                menu.remove_class("visible")
                return
            self._menu_subs = {}
            slash.add_options(
                [Option(Text(name, style=colors.brand), id=name) for name, _ in found]
            )
            slash.border_title = "Files"
            slash.highlighted = 0
            self._menu_col = 0
            self._paint_subs(None)
        menu.add_class("visible")

    def _paint_subs(self, name: str | None, typed: str = "") -> None:
        sub = self.query_one("#slash-sub", OptionList)
        slash = self.query_one("#slash", OptionList)
        sub.clear_options()
        choices = self._menu_subs.get(name or "", ())
        if typed:
            choices = tuple(n for n, _ in matching_commands(typed))
        if not choices:
            sub.remove_class("visible")
            self._menu_col = 0
        else:
            sub.add_options(
                [
                    Option(
                        Text(sub_label(name or "", c), style=self.palette.text), id=c
                    )
                    for c in choices
                ]
            )
            sub.border_title = name or ""
            sub.highlighted = 0
            sub.add_class("visible")
        slash.set_class(self._menu_col == 0, "active")
        sub.set_class(self._menu_col == 1, "active")

    def slash_visible(self) -> bool:
        return self.query_one("#menu", Horizontal).has_class("visible")

    def _menu_list(self) -> OptionList:
        return self.query_one("#slash-sub" if self._menu_col else "#slash", OptionList)

    def move_slash(self, step: int) -> None:
        listing = self._menu_list()
        if listing.option_count:
            current = listing.highlighted or 0
            listing.highlighted = (current + step) % listing.option_count

    def _picked(self, listing: OptionList) -> str | None:
        if listing.highlighted is None or not listing.option_count:
            return None
        return listing.get_option_at_index(listing.highlighted).id

    def menu_inside(self) -> bool:
        """Right arrow: into the highlighted command's choices."""
        if self._menu_col == 1:
            return True
        name = self._picked(self.query_one("#slash", OptionList))
        if not name or not self._menu_subs.get(name):
            return False
        self._menu_col = 1
        self._paint_subs(name)
        prompt = self.query_one("#prompt", PromptBox)
        prompt.text = name + " "  # typing now narrows the choices
        prompt.move_cursor(prompt.document.end)
        return True

    def menu_back(self) -> bool:
        """Left arrow: back to the commands."""
        if self._menu_col == 0:
            return False
        self._menu_col = 0
        name = self._picked(self.query_one("#slash", OptionList))
        prompt = self.query_one("#prompt", PromptBox)
        if " " in prompt.text:
            command = prompt.text.split()[0]
            self._menu_return = command
            prompt.text = "/"  # the menu repaints with every command again
            prompt.move_cursor(prompt.document.end)
            return True
        self._paint_subs(name)
        return True

    def menu_enter(self) -> bool:
        """Enter in the menu. True when the command is complete and should be
        sent; False when it went into a command's choices or filled in a
        file or an argument for the user to finish."""
        if self._menu_col == 0:
            name = self._picked(self.query_one("#slash", OptionList))
            if name and self._menu_subs.get(name):
                return not self.menu_inside()
            self.complete_slash(name)
            return bool(name) and not name.startswith("@")
        choice = self._picked(self.query_one("#slash-sub", OptionList))
        self.complete_slash(choice)
        return bool(choice) and "<" not in choice

    def complete_slash(self, name: str | None = None) -> None:
        if name is None:
            name = self._picked(self._menu_list())
        self.query_one("#menu", Horizontal).remove_class("visible")
        if not name:
            return
        prompt = self.query_one("#prompt", PromptBox)
        if name.startswith("@"):
            path = name[1:]
            if " " in path:
                path = f'"{path}"'
            at = prompt.text.rfind("@")
            ending = "" if name.endswith("/") else " "
            prompt.text = prompt.text[: max(at, 0)] + "@" + path + ending
        else:
            prompt.text = completion_text(name)
        prompt.move_cursor(prompt.document.end)

    def history_step(self, step: int) -> None:
        text = self.history.previous() if step < 0 else self.history.next()
        if text is None:
            return
        prompt = self.query_one("#prompt", PromptBox)
        prompt.text = text
        prompt.move_cursor(prompt.document.end)

    # --- actions ----------------------------------------------------------------------

    def action_cancel(self) -> None:
        if self._stopped:
            self.exit(self._exit_code)
            return
        if self._question is not None:
            self._answer(None if not self._question.yes_no else "n")
            return
        if self.talk.recording:
            self.talk.stop()
            return
        if self.slash_visible():
            self.query_one("#menu", Horizontal).remove_class("visible")
            return
        if self.query_one("#help").has_class("visible"):
            self.query_one("#help").remove_class("visible")
            return
        if (
            self.bridge is not None
            and self._busy_since is not None
            and self.bridge.cancel()
        ):
            self._hide_card()
            self._on_output("\n[cancelled]\n")

    def action_quit_grandpa(self) -> None:
        if self._stopped:
            self.exit(self._exit_code)
        elif self.bridge is not None and self.bridge.alive:
            self.bridge.quit()
        else:
            self.exit(self._exit_code)

    def action_clear_screen(self) -> None:
        self.query_one("#log", VerticalScroll).remove_children()
        self._block = None

    def action_scroll_log(self, direction: int) -> None:
        log = self.query_one("#log", VerticalScroll)
        if direction < 0:
            log.scroll_page_up(animate=False)
        else:
            log.scroll_page_down(animate=False)

    def set_theme(self, name: str) -> None:
        self.palette = THEMES[name]
        self.theme = f"grandpa-{name}"
        save_settings({"theme": name})
        for message in self.query(Message):
            message.repaint(self.palette)
        self._paint_chrome()
        self.notify_status(f"{name.title()} theme", "info")

    def action_toggle_theme(self) -> None:
        self.set_theme("light" if self.palette.name == "dark" else "dark")

    def action_toggle_help(self) -> None:
        panel = self.query_one("#help", Static)
        if panel.has_class("visible"):
            panel.remove_class("visible")
            return
        self._paint_help()
        panel.add_class("visible")

    def action_talk(self) -> None:
        if self.talk.recording:
            self.talk.stop()
            return
        if self.talk.start():
            self.notify_status("Listening… speak now (F2 again to finish)", "voice", 15)

    def _set_level(self, rms: float) -> None:
        self._level = rms

    def _on_heard(self, text: str) -> None:
        self._notice = None
        prompt = self.query_one("#prompt", PromptBox)
        joiner = " " if prompt.text and not prompt.text.endswith((" ", "\n")) else ""
        prompt.insert(joiner + text)
        prompt.focus()
        self.notify_status("Heard you. Check the text, then press Enter.", "success")

    def set_speak(self, enabled: bool) -> None:
        self.reply_voice.enabled = enabled
        save_settings({"speak_replies": enabled})
        self.notify_status(
            "Grandpa will read replies aloud" if enabled else "Reading aloud is off",
            "voice" if enabled else "info",
        )
        self._paint_chrome()

    def action_toggle_speak(self) -> None:
        self.set_speak(not self.reply_voice.enabled)

    def last_reply(self) -> str | None:
        return next((t.text for t in reversed(self.turns) if t.role == "grandpa"), None)

    def action_copy_reply(self) -> None:
        reply = self.last_reply()
        if not reply:
            self.notify_status("No reply to copy yet", "error")
            return
        if copy_text(reply):
            self.notify_status("Copied Grandpa's last reply", "success")
            return
        # No clipboard tool: terminals that support OSC 52 still get it.
        self.copy_to_clipboard(reply)
        self.notify_status("Copied (through the terminal)", "success")

    def action_pick_model(self) -> None:
        if self._busy_since is not None or self.bridge is None:
            self.notify_status("Wait for the current reply (Esc cancels it)", "error")
            return
        self.send_message("/model")

    def action_retry(self) -> None:
        if not self.last_sent:
            self.notify_status("Nothing to retry yet", "error")
            return
        if self._busy_since is not None or self.bridge is None:
            self.notify_status("Wait for the current reply (Esc cancels it)", "error")
            return
        self.send_message(self.last_sent)

    def export_conversation(self) -> Path | None:
        if not self.turns:
            self.notify_status("Nothing to export yet", "error")
            return None
        try:
            from grandpa.core.runtime_paths import grandpa_home

            folder = grandpa_home() / "exports"
        except Exception:  # noqa: BLE001
            folder = Path.home() / ".grandpa" / "exports"
        try:
            path = export_markdown(self.turns, folder)
        except OSError as exc:
            self.notify_status(f"Export failed: {exc}", "error")
            return None
        self.notify_status(f"Saved {path}", "success", 10)
        return path

    # --- header, help and status ---------------------------------------------------------

    def notify_status(
        self, text: str, role: str = "info", seconds: float = 5.0
    ) -> None:
        self._notice = (text, role, time.monotonic() + seconds)
        self._update_status()

    def _paint_chrome(self) -> None:
        colors = self.palette
        right = Text()
        if self.reply_voice.enabled:
            right.append("speaking replies  ·  ", style=colors.voice)
        model = self._model_name() if not self.query(Welcome) else ""
        if model:
            right.append("\u25cf ", style=colors.success)
            right.append(model_label(model), style=colors.text)
        header = Table.grid(expand=True)
        header.add_column(justify="right")
        header.add_row(right)
        try:
            self.query_one("#header", Static).update(header)
        except NoMatches:
            return
        for welcome in self.query(Welcome):
            welcome.repaint(colors)
        for picker in self.query(Picker):
            picker.repaint(colors)
        if self.query_one("#help").has_class("visible"):
            self._paint_help()
        self._update_status()

    def _paint_help(self) -> None:
        colors = self.palette
        text = Text()
        text.append("Keyboard\n", style=Style(color=colors.brand, bold=True))
        for key, about in HELP_TEXT:
            text.append(f"  {key:<24}", style=colors.grandpa)
            text.append(f"{about}\n", style=colors.text)
        text.append(
            "\nGrandpa's own commands\n", style=Style(color=colors.brand, bold=True)
        )
        for name, about in LOCAL_COMMANDS:
            text.append(f"  {name:<24}", style=colors.user)
            text.append(f"{about}\n", style=colors.text)
        text.append(
            "\nType / to see every command.  Esc closes this.", style=colors.muted
        )
        self.query_one("#help", Static).update(text)

    _model_cache: str | None = None

    def _model_name(self) -> str:
        if self._model_cache is None:
            try:
                from grandpa.core.config import load_config

                config = load_config()
                self._model_cache = str(config.intelligence.default_model or "")
            except Exception:  # noqa: BLE001
                self._model_cache = ""
            for i, arg in enumerate(self._chat_args):
                if arg in {"-m", "--model"} and i + 1 < len(self._chat_args):
                    self._model_cache = self._chat_args[i + 1]
        return self._model_cache

    _FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def _tick(self) -> None:
        if self._card is not None:
            self._card.repaint(self.palette)
        if self._busy_since is not None or self.talk.recording or self._notice:
            self._spinner = (self._spinner + 1) % len(self._FRAMES)
            self._update_status()

    def _role_colour(self, role: str) -> str:
        colors = self.palette
        return {
            "error": colors.error,
            "success": colors.success,
            "voice": colors.voice,
            "info": colors.info,
        }.get(role, colors.text)

    def _update_status(self) -> None:
        try:
            status = self.query_one("#status", Static)
        except NoMatches:  # the screen is already closing
            return
        colors = self.palette
        text = Text()
        if self._notice and time.monotonic() > self._notice[2]:
            self._notice = None
        if self._stopped:
            text.append("■ stopped", style=colors.error)
            text.append("  ·  ctrl+d to close", style=colors.muted)
        elif self.talk.recording:
            bars = min(8, int(self._level / 120))
            text.append("● ", style=colors.error)
            text.append("Listening… ", style=colors.voice)
            text.append("▮" * bars + "▯" * (8 - bars), style=colors.voice)
            text.append("  ·  F2 to finish · esc to stop", style=colors.muted)
        elif self._question is not None:
            text.append("● waiting for your answer", style=colors.thinking)
            if self._question.yes_no:
                hint = "  ·  ← → choose  ·  enter  ·  y / n  ·  esc = no"
            elif self._question.kind == "choose":
                hint = "  ·  ↑ ↓ choose  ·  enter"
            else:
                hint = "  ·  type the answer  ·  enter"
            text.append(hint, style=colors.muted)
        elif self._notice:
            message, role, _until = self._notice
            text.append(message, style=self._role_colour(role))
        elif self._busy_since is not None:
            text.append("esc to cancel", style=colors.muted)
        status.update(text)
        status.set_class(not text.plain, "idle")

    @staticmethod
    def _history_path() -> Path | None:
        try:
            from grandpa.core.runtime_paths import grandpa_home

            return grandpa_home() / "tui_history"
        except Exception:  # noqa: BLE001
            return None


def can_run_fullscreen() -> bool:
    """A real interactive terminal, so the full-screen app can draw."""
    import sys

    return sys.stdin.isatty() and sys.stdout.isatty()


def set_terminal_title(title: str) -> None:
    """Name the terminal tab (VS Code, Windows Terminal) after Grandpa rather
    than the process ("python") that runs it."""
    import sys

    try:
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.kernel32.SetConsoleTitleW(title)
        if sys.stdout.isatty():
            sys.stdout.write(f"\x1b]0;{title}\x07")
            sys.stdout.flush()
    except Exception:  # noqa: BLE001 - a title is never worth failing over
        pass


def run(chat_args: Iterable[str] = ()) -> int:
    set_terminal_title("Grandpa")
    app = GrandpaApp(chat_args=chat_args)
    try:
        from grandpa.frontend.tui.themes import load_settings

        app.reply_voice.enabled = bool(load_settings().get("speak_replies", False))
    except Exception:  # noqa: BLE001
        pass
    result = app.run()
    return int(result or 0)


__all__ = [
    "GrandpaApp",
    "InputHistory",
    "LOCAL_COMMANDS",
    "SLASH_COMMANDS",
    "all_commands",
    "can_run_fullscreen",
    "completion_text",
    "fit_text",
    "matching_commands",
    "run",
]
