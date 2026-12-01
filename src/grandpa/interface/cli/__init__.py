"""Command-line interface for Grandpa (Click-based)."""

from __future__ import annotations

import importlib
from collections.abc import Sequence

import click

import grandpa


class LazyCommand(click.Command):
    """Click command that imports its implementation only when invoked."""

    def __init__(
        self,
        name: str,
        import_path: str,
        *,
        short_help: str = "",
        optional_modules: Sequence[str] = (),
        install_hint: str = "",
    ) -> None:
        super().__init__(
            name=name,
            short_help=short_help,
            add_help_option=False,
            context_settings={
                "ignore_unknown_options": True,
                "allow_extra_args": True,
            },
        )
        self.import_path = import_path
        self.optional_modules = tuple(optional_modules)
        self.install_hint = install_hint

    def _load(self) -> click.Command:
        module_name, command_name = self.import_path.rsplit(":", 1)
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name in self.optional_modules:
                hint = self.install_hint or f"Install missing dependency: {exc.name}"
                raise click.ClickException(
                    f'The "{self.name}" command requires optional dependencies.\n'
                    f"{hint}\n"
                    "Then retry the command."
                ) from exc
            raise
        return getattr(module, command_name)

    def invoke(self, ctx: click.Context) -> object:
        command = self._load()
        return command.main(
            args=list(ctx.args),
            prog_name=ctx.info_name,
            standalone_mode=False,
            obj=ctx.obj,
        )


def _lazy(
    name: str,
    import_path: str,
    *,
    short_help: str = "",
    optional_modules: Sequence[str] = (),
    install_hint: str = "",
    hidden: bool = False,
) -> LazyCommand:
    command = LazyCommand(
        name,
        import_path,
        short_help=short_help,
        optional_modules=optional_modules,
        install_hint=install_hint,
    )
    command.hidden = hidden
    return command


@click.group(
    name="grandpa",
    help="Grandpa — modular AI assistant backend",
    invoke_without_command=True,
)
@click.version_option(version=grandpa.__version__, prog_name="Grandpa")
@click.option("--verbose", is_flag=True, default=False, help="Enable debug logging")
@click.option("--quiet", is_flag=True, default=False, help="Suppress non-error output")
@click.option(
    "--fullscreen/--no-fullscreen",
    "fullscreen",
    default=None,
    help="Run chat in full-screen alternate terminal buffer.",
)
@click.pass_context
def cli(
    ctx: click.Context, verbose: bool, quiet: bool, fullscreen: bool | None
) -> None:
    """Top-level CLI group."""
    from grandpa.interface.cli.log_config import setup_logging

    # Before anything else can print. quiet_model_downloads() has always done
    # the right thing and was called from three places -- bubble_cmd,
    # voice_cmd and ui/bridge -- none of which is where onboarding runs. A
    # huggingface_hub bar drew over an interactive prompt and its text ended
    # up stored as a display name, greeting the user as "Mr. vocabulary.txt:
    # 460kB [00:00, 2.65MB/s]" on every launch. Three doors were guarded and
    # the building had more, so the guard belongs at the entrance: every
    # command, including the launcher's onboarding, is now covered by one
    # call. It only sets an environment variable and flips a library flag, so
    # it is cheap enough to run unconditionally, and it never raises.
    from grandpa.interface.voice.accuracy import quiet_model_downloads

    quiet_model_downloads()

    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["quiet"] = quiet
    ctx.obj["fullscreen"] = fullscreen
    setup_logging(verbose=verbose, quiet=quiet)

    # Check for updates on interactive commands.
    if ctx.invoked_subcommand:
        # One small file replace, so `grandpa oops` can say what was
        # running when something broke. Guarded on there being a
        # subcommand, so `grandpa --help` writes nothing, and it never
        # raises -- a breadcrumb must not be able to fail a command.
        from grandpa.platform.diagnostics.oops import (
            command_for_breadcrumb,
            record_command,
        )

        # Corroborated against what click parsed, so an embedding's own
        # command line cannot be recorded as grandpa's.
        record_command(command_for_breadcrumb(ctx.invoked_subcommand))

    if not quiet and ctx.invoked_subcommand:
        from grandpa.interface.cli._version_check import check_for_updates

        check_for_updates(ctx.invoked_subcommand)

    # First-run guard — routes bare `Grandpa` to chat or init.
    if ctx.invoked_subcommand is None:
        from grandpa.interface.cli._first_run import check_and_route

        check_and_route(ctx)


cli.add_command(
    _lazy("init", "grandpa.interface.cli.init_cmd:init", short_help="Initialize Grandpa.")
)
cli.add_command(
    _lazy(
        "launcher",
        "grandpa.interface.cli.launcher:launcher",
        short_help="Launch interactive menu.",
    )
)
cli.add_command(_lazy("ask", "grandpa.interface.cli.ask:ask", short_help="Ask Grandpa once."))
cli.add_command(
    _lazy(
        "approve",
        "grandpa.interface.cli.approve_cmd:approve",
        short_help="Redeem an approval code for a staged action.",
    )
)
cli.add_command(
    _lazy("chat", "grandpa.interface.cli.chat_cmd:chat", short_help="Start chat mode.")
)
cli.add_command(
    _lazy(
        "app",
        "grandpa.interface.cli.app_cmd:app",
        short_help="Desktop app: chat window like ChatGPT/Claude.",
    )
)
cli.add_command(
    _lazy(
        "tui",
        "grandpa.interface.cli.tui_cmd:tui",
        short_help="Full-screen terminal interface (also bare `grandpa`).",
    )
)
cli.add_command(
    _lazy(
        "apps", "grandpa.interface.cli.apps_cmd:apps", short_help="Scan and query installed apps."
    )
)
cli.add_command(
    _lazy(
        "projects",
        "grandpa.interface.cli.projects_cmd:projects",
        short_help="Manage developer projects.",
    )
)
cli.add_command(
    _lazy(
        "project",
        "grandpa.interface.cli.project_cmd:project_group",
        short_help="Autonomous development workflow V1.",
    )
)
cli.add_command(
    _lazy(
        "roadmap",
        "grandpa.interface.cli.roadmap_cmd:roadmap_group",
        short_help="Manage project roadmaps and milestones.",
    )
)
cli.add_command(
    _lazy(
        "screen",
        "grandpa.interface.cli.screen_cmd:screen",
        short_help="Inspect the screen read-only.",
    )
)
cli.add_command(
    _lazy(
        "vision",
        "grandpa.interface.cli.vision_cmd:vision",
        short_help="Inspect the visible UI element graph.",
    )
)
cli.add_command(
    _lazy(
        "automation",
        "grandpa.interface.cli.automation_cmd:automation",
        short_help="Safely automate visible Windows controls.",
    )
)
cli.add_command(
    _lazy(
        "workflow",
        "grandpa.interface.cli.workflow_cmd:workflow",
        short_help="List, check and run YAML workflows.",
    )
)
cli.add_command(
    _lazy(
        "mcp",
        "grandpa.interface.cli.mcp_cmd:mcp",
        short_help="External MCP servers: list, test, call, off/on.",
    )
)
cli.add_command(
    _lazy(
        "plugin",
        "grandpa.interface.cli.plugin_cmd:plugin",
        short_help="Plugins: list, enable, disable, call.",
    )
)
cli.add_command(
    _lazy(
        "plan",
        "grandpa.interface.cli.plan_cmd:plan",
        short_help="Create and run verified multi-step plans.",
    )
)
cli.add_command(
    _lazy("serve", "grandpa.interface.cli.serve:serve", short_help="Run the API server.")
)
cli.add_command(
    _lazy(
        "server",
        "grandpa.interface.cli.server_cmd:server",
        short_help="Pironman home server: pair, status, --headless.",
    )
)
_model_command = _lazy("model", "grandpa.interface.cli.model:model", short_help="Manage models.")
cli.add_command(_model_command)
# `grandpa models` is an alias: the same command object under a second name.
cli.add_command(_model_command, name="models")
cli.add_command(
    _lazy("memory", "grandpa.interface.cli.memory_cmd:memory", short_help="Manage memory.")
)
cli.add_command(
    _lazy(
        "profile", "grandpa.interface.cli.profile_cmd:profile", short_help="Manage local profile."
    )
)
cli.add_command(
    _lazy(
        "telemetry",
        "grandpa.interface.cli.telemetry_cmd:telemetry",
        short_help="Telemetry controls.",
    )
)
cli.add_command(
    _lazy(
        "scheduler",
        "grandpa.interface.cli.scheduler_cmd:scheduler",
        short_help="Scheduled tasks.",
    )
)
cli.add_command(
    _lazy(
        "reminders",
        "grandpa.interface.cli.reminders_cmd:reminders",
        short_help="Local reminders.",
    )
)
cli.add_command(
    _lazy(
        "startup",
        "grandpa.interface.cli.startup_cmd:startup",
        short_help="Windows startup integration.",
    )
)
cli.add_command(
    _lazy(
        "tray",
        "grandpa.interface.cli.tray_cmd:tray",
        short_help="Windows system tray controller.",
    )
)
cli.add_command(
    _lazy("doctor", "grandpa.interface.cli.doctor_cmd:doctor", short_help="Check readiness.")
)
cli.add_command(
    _lazy(
        "setup",
        "grandpa.interface.cli.setup_cmd:setup",
        short_help="First-run wizard: config, models, voices.",
    )
)
cli.add_command(
    _lazy("speak", "grandpa.interface.cli.speak_cmd:speak", short_help="Speak text aloud.")
)
cli.add_command(
    _lazy(
        "do",
        "grandpa.interface.cli.do_cmd:do",
        short_help="Run one quick command: grandpa do open notepad",
    )
)
cli.add_command(
    _lazy(
        "voice-operator",
        "grandpa.interface.cli.voice_operator_cmd:voice_operator",
        short_help="Start voice operator mode.",
    )
)
cli.add_command(
    _lazy(
        "devices",
        "grandpa.interface.cli.devices_cmd:devices",
        short_help="Pair phones on your Wi-Fi.",
    )
)
cli.add_command(
    _lazy(
        "wake",
        "grandpa.interface.cli.wake_cmd:wake",
        short_help='The "Hey Grandpa" wake word.',
    )
)
cli.add_command(
    _lazy(
        "voice",
        "grandpa.interface.cli.voice_cmd:voice",
        short_help="Start voice assistant or run voice diagnostics.",
    )
)
cli.add_command(
    _lazy(
        "gmail", "grandpa.interface.cli.gmail_cmd:gmail", short_help="Manage Gmail integration."
    )
)
cli.add_command(
    _lazy(
        "calendar",
        "grandpa.interface.cli.calendar_cmd:calendar",
        short_help="Manage Google Calendar integration.",
    )
)
cli.add_command(
    _lazy("notes", "grandpa.interface.cli.notes_cmd:notes", short_help="Manage local notes.")
)
cli.add_command(
    _lazy(
        "oops",
        "grandpa.interface.cli.oops_cmd:oops",
        short_help="Record a problem, with the context that makes it diagnosable.",
    )
)
cli.add_command(
    _lazy(
        "downloads",
        "grandpa.interface.cli.downloads_cmd:downloads",
        short_help="Inspect and organize Downloads.",
    )
)
cli.add_command(
    _lazy("search", "grandpa.interface.cli.search_cmd:search", short_help="Search the web.")
)
cli.add_command(
    _lazy(
        "browser",
        "grandpa.interface.cli.browser_cmd:browser",
        short_help="Browser intelligence & page understanding.",
    )
)
cli.add_command(
    _lazy(
        "orb",
        "grandpa.interface.cli.avatar_cmd:orb",
        short_help="Grandpa's orb ring: \"Hey Grandpa\", Ctrl+Win, chat panel.",
    )
)
cli.add_command(
    _lazy(
        "avatar",
        "grandpa.interface.cli.avatar_cmd:avatar_3d",
        short_help="Grandpa's 3D avatar (on hold; early preview). The ring is `grandpa orb`.",
    )
)
cli.add_command(
    _lazy("agents", "grandpa.interface.cli.agent_cmd:agent", short_help="Manage agents.")
)
cli.add_command(
    _lazy(
        "agent",
        "grandpa.interface.cli.agent_run_cmd:agent_group",
        short_help="Grandpa Agent Runtime V1.",
    )
)
cli.add_command(
    _lazy("skill", "grandpa.interface.cli.skill_cmd:skill", short_help="Manage skills.")
)
cli.add_command(
    _lazy(
        "sprint",
        "grandpa.interface.cli.sprint_cmd:sprint_group",
        short_help="Autonomous Sprint Runner V1.",
    )
)
cli.add_command(
    _lazy(
        "start", "grandpa.interface.cli.daemon_cmd:start", short_help="Start background services."
    )
)
cli.add_command(
    _lazy("stop", "grandpa.interface.cli.daemon_cmd:stop", short_help="Stop background services.")
)
cli.add_command(
    _lazy(
        "restart",
        "grandpa.interface.cli.daemon_cmd:restart",
        short_help="Restart background services.",
    )
)
cli.add_command(
    _lazy("status", "grandpa.interface.cli.daemon_cmd:status", short_help="Show service status.")
)
cli.add_command(
    _lazy("vault", "grandpa.interface.cli.vault_cmd:vault", short_help="Manage vault secrets.")
)
cli.add_command(
    _lazy(
        "operators",
        "grandpa.interface.cli.operators_cmd:operators",
        short_help="Manage operators.",
    )
)
cli.add_command(
    _lazy(
        "quickstart",
        "grandpa.interface.cli.quickstart_cmd:quickstart",
        short_help="Run quickstart.",
    )
)
cli.add_command(_lazy("tool", "grandpa.interface.cli.tool_cmd:tool", short_help="Tool commands."))
cli.add_command(
    _lazy(
        "registry", "grandpa.interface.cli.registry_cmd:registry", short_help="Registry commands."
    )
)
cli.add_command(
    _lazy("config", "grandpa.interface.cli.config_cmd:config", short_help="Manage config.")
)
cli.add_command(
    _lazy("scan", "grandpa.interface.cli.scan_cmd:scan", short_help="Run privacy scans.")
)
cli.add_command(
    _lazy(
        "self-update",
        "grandpa.interface.cli.self_update_cmd:self_update",
        short_help="Check for updates.",
    )
)
cli.add_command(
    _lazy(
        "_bootstrap",
        "grandpa.interface.cli._bootstrap:bootstrap_cmd",
        short_help="Bootstrap helper.",
        hidden=True,
    )
)


def main() -> None:
    """Entry point registered as ``Grandpa`` console script."""
    import sys

    if sys.platform == "win32":
        for _stream in (sys.stdout, sys.stderr):
            if hasattr(_stream, "reconfigure"):
                try:
                    _stream.reconfigure(encoding="utf-8", errors="replace")
                except (AttributeError, OSError):
                    pass

    # A command that hangs should say what it was doing. Off unless
    # GRANDPA_STALL_TIMEOUT is set, so nobody pays for a watchdog they did not
    # ask for; when it is set, a stalled process writes every thread's stack to
    # GRANDPA_HOME/stalled-stacks.log instead of dying silently under a kill.
    from grandpa.platform.diagnostics import stall

    stall.arm()
    try:
        cli()
    finally:
        stall.disarm()


__all__ = ["cli", "main"]
