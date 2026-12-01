"""Local-only profile management commands."""

from __future__ import annotations

import click
from rich.console import Console

from grandpa.database.profile import (
    configure_profile,
    format_profile,
    load_profile,
    reset_profile,
)
from grandpa.frontend.cli._tty import require_confirmation


@click.group(invoke_without_command=True)
@click.pass_context
def profile(ctx: click.Context) -> None:
    """Show or configure Grandpa's local profile."""

    if ctx.invoked_subcommand is None:
        Console().print(format_profile(load_profile()))


@profile.command("edit")
def edit_profile() -> None:
    """Edit one local profile field."""

    console = Console()
    console.print("1. Edit display name")
    console.print("2. Edit preferred title")
    console.print("3. Edit email")
    console.print("4. Reset profile")
    console.print("5. Back")
    action = click.prompt(
        "Select profile action",
        type=click.Choice(("1", "2", "3", "4", "5")),
        default="5",
    )
    if action in {"1", "2", "3"}:
        configure_profile(
            console=console,
            interactive=True,
            edit_username=action == "1",
            edit_title=action == "2",
            edit_email=action == "3",
        )
    elif action == "4":
        confirmed = click.confirm("Reset local profile?", default=False)
        if confirmed:
            reset_profile(confirmed=True)
            click.echo(
                "Profile reset. Onboarding will run at the next interactive launch."
            )
        else:
            click.echo("Profile reset cancelled.")
    else:
        return
    console.print(format_profile(load_profile()))


@profile.command("reset")
@click.option("--yes", is_flag=True, help="Reset without prompting for confirmation.")
def reset_profile_command(yes: bool) -> None:
    """Reset onboarding while preserving current local preferences."""

    if not require_confirmation(
        "Reset local profile?", yes=yes, cancelled="Profile reset cancelled."
    ):
        return
    reset_profile(confirmed=True)
    click.echo("Profile reset. Onboarding will run at the next interactive launch.")


__all__ = ["profile"]
