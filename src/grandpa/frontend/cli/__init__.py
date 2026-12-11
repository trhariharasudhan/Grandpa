"""The ``grandpa`` command.

Every subcommand is listed once in :data:`COMMANDS` and imported only when it
runs, so ``grandpa --help`` and quick commands start fast and a broken or
missing optional library only affects its own command.
"""

from __future__ import annotations

import importlib
from typing import NamedTuple

import click

import grandpa


class Entry(NamedTuple):
    name: str
    target: str
    """``module:attribute`` of the click command."""
    help: str


C = "grandpa.frontend.cli."

COMMANDS: tuple[Entry, ...] = (
    # talking to Grandpa
    Entry("chat", C + "chat_cmd:chat", "Chat with Grandpa in the terminal."),
    Entry(
        "tui",
        C + "tui_cmd:tui",
        "Full-screen terminal interface (also bare `grandpa`).",
    ),
    Entry("app", C + "app_cmd:app", "Desktop app: a chat window."),
    Entry("orb", C + "avatar_cmd:orb", 'The orb: "Hey Grandpa", Ctrl+Win, chat panel.'),
    Entry(
        "orb-key",
        C + "orb_key_cmd:orb_key",
        "Listen for Ctrl+Alt+A to open and close the orb.",
    ),
    Entry("grid", C + "grid_cmd:grid", "Screen grid overlay (started by 'show grid')."),
    Entry(
        "avatar",
        C + "avatar_cmd:avatar_3d",
        "3D avatar preview (on hold; use `grandpa orb`).",
    ),
    Entry(
        "voice",
        C + "voice_cmd:voice",
        "Talk by voice, or check the microphone and speakers.",
    ),
    Entry(
        "voice-operator",
        C + "voice_operator_cmd:voice_operator",
        "Hands-free voice operator mode.",
    ),
    Entry("wake", C + "wake_cmd:wake", 'The "Hey Grandpa" wake word.'),
    Entry("speak", C + "speak_cmd:speak", "Say some text aloud."),
    Entry("launcher", C + "launcher:launcher", "Numbered menu of everything."),
    # doing things on the PC
    Entry("do", C + "do_cmd:do", "Run one quick command: grandpa do open notepad"),
    Entry(
        "approve", C + "approve_cmd:approve", "Approve a staged action with its code."
    ),
    Entry("apps", C + "apps_cmd:apps", "Find installed apps."),
    Entry("screen", C + "screen_cmd:screen", "Look at the screen (read-only)."),
    Entry("vision", C + "vision_cmd:vision", "List the controls visible on screen."),
    Entry(
        "automation",
        C + "automation_cmd:automation",
        "Press visible Windows controls safely.",
    ),
    Entry("browser", C + "browser_cmd:browser", "Open and read web pages."),
    Entry("search", C + "search_cmd:search", "Search the web."),
    Entry(
        "downloads",
        C + "downloads_cmd:downloads",
        "Look at and tidy the Downloads folder.",
    ),
    Entry(
        "workflow", C + "workflow_cmd:workflow", "List, check and run routines (YAML)."
    ),
    Entry("plan", C + "plan_cmd:plan", "Make and run checked multi-step plans."),
    Entry("reminders", C + "reminders_cmd:reminders", "Reminders."),
    Entry("notes", C + "notes_cmd:notes", "Notes."),
    Entry("gmail", C + "gmail_cmd:gmail", "Gmail."),
    Entry("calendar", C + "calendar_cmd:calendar", "Google Calendar."),
    # building software with Grandpa
    Entry("projects", C + "projects_cmd:projects", "Your code projects."),
    Entry(
        "project", C + "project_cmd:project_group", "Develop a project step by step."
    ),
    Entry(
        "roadmap", C + "roadmap_cmd:roadmap_group", "Project roadmaps and milestones."
    ),
    Entry("sprint", C + "sprint_cmd:sprint_group", "Run a planned sprint of tasks."),
    Entry("agent", C + "agent_run_cmd:agent_group", "Run a task with Grandpa's agent."),
    # what Grandpa knows and can do
    Entry("memory", C + "memory_cmd:memory", "What Grandpa remembers about you."),
    Entry("profile", C + "profile_cmd:profile", "Your name and title."),
    Entry("skill", C + "skill_cmd:skill", "Skills: list, show, run, add, remove."),
    Entry("plugin", C + "plugin_cmd:plugin", "Plugins: list, enable, disable, call."),
    Entry("mcp", C + "mcp_cmd:mcp", "MCP servers: list, test, call, off/on."),
    Entry("model", C + "model:model", "Models: list, pull, use, remove."),
    # setup and upkeep
    Entry("setup", C + "setup_cmd:setup", "First-run wizard: config, models, voices."),
    Entry("init", C + "init_cmd:init", "Write ~/.grandpa/config.toml for this PC."),
    Entry("config", C + "config_cmd:config", "Show and change settings."),
    Entry("doctor", C + "doctor_cmd:doctor", "Check that everything works."),
    Entry(
        "oops",
        C + "oops_cmd:oops",
        "Note a problem with what was going on at the time.",
    ),
    Entry(
        "vault", C + "vault_cmd:vault", "Keys and passwords Grandpa keeps encrypted."
    ),
    Entry("startup", C + "startup_cmd:startup", "Start Grandpa with Windows."),
    Entry("tray", C + "tray_cmd:tray", "System tray icon."),
    Entry("start", C + "daemon_cmd:start", "Start the background services."),
    Entry("stop", C + "daemon_cmd:stop", "Stop the background services."),
    Entry("restart", C + "daemon_cmd:restart", "Restart the background services."),
    Entry("status", C + "daemon_cmd:status", "Are the background services running?"),
    # the local API and other devices
    Entry("serve", C + "serve:serve", "Run Grandpa's local API."),
    Entry("server", C + "server_cmd:server", "Home server: pair, status, --headless."),
    Entry("devices", C + "devices_cmd:devices", "Pair phones on your Wi-Fi."),
)


#: What ``grandpa --help`` shows: the commands a user needs day to day. The
#: rest still work and are listed by ``grandpa commands``.
EVERYDAY = (
    "chat",
    "app",
    "orb",
    "voice",
    "do",
    "reminders",
    "notes",
    "gmail",
    "calendar",
    "search",
    "memory",
    "model",
    "setup",
    "doctor",
    "config",
    "status",
    "startup",
)

#: The headings of ``grandpa commands``, each with the first command under it.
SECTIONS = (
    ("chat", "Talking to Grandpa"),
    ("do", "Doing things on the PC"),
    ("projects", "Building software"),
    ("memory", "What Grandpa knows and can do"),
    ("setup", "Setup and upkeep"),
    ("serve", "The local API and other devices"),
)

#: Kept so old habits still work, but never listed: ``tui`` is ``chat``
#: full-screen (bare ``grandpa`` too), ``avatar`` is on hold for ``orb``.
UNLISTED = frozenset({"tui", "avatar"})


class LazyCommand(click.Command):
    """Looks like a command in ``--help``; imports the real one when run."""

    def __init__(self, entry: Entry) -> None:
        super().__init__(
            name=entry.name,
            short_help=entry.help,
            hidden=entry.name not in EVERYDAY,
            add_help_option=False,
            context_settings={"ignore_unknown_options": True, "allow_extra_args": True},
        )
        self.import_path = entry.target

    def real_command(self) -> click.Command:
        module, attribute = self.import_path.split(":")
        return getattr(importlib.import_module(module), attribute)

    def invoke(self, ctx: click.Context) -> object:
        return self.real_command().main(
            args=list(ctx.args),
            prog_name=ctx.command_path,  # "grandpa orb", not "orb"
            standalone_mode=False,
            obj=ctx.obj,
        )


@click.group(
    name="grandpa",
    help="Grandpa -- your local AI assistant for Windows.\n\n"
    "Just `grandpa` opens the chat.",
    epilog="Every other command: grandpa commands",
    invoke_without_command=True,
)
@click.version_option(version=grandpa.__version__, prog_name="Grandpa")
@click.option("--verbose", is_flag=True, help="Show debug logging.")
@click.option("--quiet", is_flag=True, help="Show errors only.")
@click.option(
    "--fullscreen/--no-fullscreen",
    "fullscreen",
    default=None,
    help="Chat in the terminal's full-screen buffer.",
)
@click.pass_context
def cli(
    ctx: click.Context, verbose: bool, quiet: bool, fullscreen: bool | None
) -> None:
    """Runs before every subcommand."""
    from grandpa.frontend.cli.log_config import setup_logging
    from grandpa.frontend.voice.accuracy import quiet_model_downloads

    # Download progress bars must never draw over a prompt (one once ended up
    # saved as the user's display name), so they are silenced here, before
    # any command can print.
    quiet_model_downloads()

    ctx.ensure_object(dict)
    ctx.obj.update(verbose=verbose, quiet=quiet, fullscreen=fullscreen)
    _set_interface(ctx.invoked_subcommand)
    setup_logging(verbose=verbose, quiet=quiet)

    if ctx.invoked_subcommand:
        # Remember what ran, for `grandpa oops`. Never raises.
        from grandpa.core.diagnostics.oops import command_for_breadcrumb, record_command

        record_command(command_for_breadcrumb(ctx.invoked_subcommand))
    else:
        from grandpa.frontend.cli._first_run import check_and_route

        check_and_route(ctx)


# The terminal chat and the desktop app only talk; the orb, the character, voice
# and the background server may control the PC (action_layer/interface_policy).
CHAT_INTERFACES = frozenset({None, "chat", "tui", "ask", "do", "app"})
CONTROL_INTERFACES = frozenset(
    {"orb", "orb-key", "grid", "avatar", "voice", "wake", "serve", "server", "start"}
)


def _set_interface(subcommand: str | None) -> None:
    from grandpa.backend.action_layer.interface_policy import (
        CHAT,
        CONTROL,
        set_interface,
    )

    if subcommand in CHAT_INTERFACES:
        set_interface(CHAT)
    elif subcommand in CONTROL_INTERFACES:
        set_interface(CONTROL)


for _entry in COMMANDS:
    cli.add_command(LazyCommand(_entry))
# `grandpa models` is the same command as `grandpa model`.
# Hidden, so it is not listed twice.
cli.add_command(
    LazyCommand(Entry("models", C + "model:model", "Same as `grandpa model`."))
)


@cli.command("commands", hidden=True)
def list_commands() -> None:
    """Every Grandpa command, by what it is for."""
    starts = dict(SECTIONS)
    width = max(len(e.name) for e in COMMANDS) + 2
    lines: list[str] = []
    for entry in COMMANDS:
        if entry.name in UNLISTED:
            continue
        if entry.name in starts:
            lines += ["", starts[entry.name]]
        lines.append(f"  {entry.name.ljust(width)}{entry.help}")
    click.echo("\n".join(lines[1:]))
    click.echo("\nHelp on one command: grandpa <command> --help")


def main() -> None:
    """The ``grandpa`` console script."""
    import sys

    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
            except (AttributeError, OSError):
                pass

    # With GRANDPA_STALL_TIMEOUT set, a hung command writes every thread's
    # stack to GRANDPA_HOME/stalled-stacks.log instead of dying silently.
    from grandpa.core.diagnostics import stall

    stall.arm()
    try:
        cli(prog_name="grandpa")  # not "python -m grandpa" in help and errors
    finally:
        stall.disarm()


__all__ = ["COMMANDS", "cli", "main"]
