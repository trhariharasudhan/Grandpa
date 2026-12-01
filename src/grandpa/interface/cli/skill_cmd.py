"""``grandpa skill``: see, run, add and remove Grandpa's skills.

Two kinds are listed together:

* action skills, built into Grandpa (open apps, organise files, ...);
* guide skills, ``SKILL.md`` folders with written know-how
  (see :mod:`grandpa.skills.guides`).
"""

from __future__ import annotations

import json
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table


def _load_all(console: Console) -> None:
    from grandpa.skills.guides import register_guides
    from grandpa.skills.runtime.registry import ensure_default_skills_registered

    ensure_default_skills_registered()
    for problem in register_guides():
        console.print(f"[yellow]Skipped a skill:[/yellow] {problem}")


@click.group()
def skill() -> None:
    """Grandpa's skills: list, show, run, add, remove."""


@skill.command("list")
@click.option("--category", "-c", default=None, help="Only this category.")
def list_cmd(category: str | None) -> None:
    """Every skill Grandpa has."""
    from grandpa.skills.runtime.registry import list_skills

    console = Console()
    _load_all(console)
    table = Table(show_header=True, header_style="bold")
    table.add_column("Skill")
    table.add_column("Kind")
    table.add_column("Risk")
    table.add_column("What it does")
    for item in list_skills(category=category):
        table.add_row(item.name, item.category, item.risk_level, item.description)
    console.print(table)


@skill.command("show")
@click.argument("name")
def show_cmd(name: str) -> None:
    """Details of one skill."""
    from grandpa.skills.guides import find_guides
    from grandpa.skills.runtime.registry import get_skill

    console = Console()
    _load_all(console)
    try:
        item = get_skill(name)
    except KeyError as exc:
        raise click.ClickException(f"No skill called '{name}'.") from exc
    console.print(f"[bold]{item.name}[/bold] ({item.category}, risk {item.risk_level})")
    console.print(item.description)
    if item.approval_required:
        console.print("Asks before it runs.")
    for param in item.parameters:
        need = "needed" if param.required else "optional"
        console.print(f"  {param.name} ({need}): {param.description}")
    guides = {g.name: g for g in find_guides()[0]}
    if item.name in guides:
        console.print(f"\n[dim]{guides[item.name].path}[/dim]")


@skill.command("run")
@click.argument("name")
@click.option("--arg", "-a", "args", multiple=True, help="A value as key=value.")
@click.option("--dry-run", is_flag=True, help="Say what would happen, change nothing.")
@click.option("--yes", is_flag=True, help="Approve a skill that asks first.")
def run_cmd(name: str, args: tuple[str, ...], dry_run: bool, yes: bool) -> None:
    """Run a skill."""
    from grandpa.skills.runtime.registry import execute_skill
    from grandpa.skills.runtime.runtime import SkillExecutionContext

    console = Console()
    _load_all(console)
    params: dict[str, str] = {}
    for item in args:
        key, sep, value = item.partition("=")
        if not sep or not key.strip():
            raise click.ClickException(f"'{item}' is not key=value.")
        params[key.strip()] = value
    context = SkillExecutionContext(
        user_request=f"grandpa skill run {name}",
        dry_run=dry_run,
        approval_state="approved" if yes else "none",
        source="cli",
    )
    try:
        result = execute_skill(name, params, context)
    except KeyError as exc:
        raise click.ClickException(f"No skill called '{name}'.") from exc
    console.print(result.message)
    if result.data and result.data.get("guide") is None:
        console.print_json(json.dumps(result.data, default=str))
    if result.status == "approval_required":
        console.print("[yellow]Run again with --yes to approve it.[/yellow]")
    if not result.ok and result.status != "approval_required":
        raise SystemExit(1)


@skill.command("add")
@click.argument("source", type=click.Path(exists=True, path_type=Path))
def add_cmd(source: Path) -> None:
    """Add a guide skill: a folder with a SKILL.md, or a SKILL.md file."""
    from grandpa.skills.guides import GuideError, add_guide

    try:
        guide = add_guide(source)
    except GuideError as exc:
        raise click.ClickException(str(exc)) from exc
    Console().print(f"Added [bold]{guide.name}[/bold]: {guide.description}")


@skill.command("remove")
@click.argument("name")
@click.option("--yes", is_flag=True, help="Do not ask.")
def remove_cmd(name: str, yes: bool) -> None:
    """Remove a guide skill you added (built-in skills stay)."""
    from grandpa.interface.cli._tty import require_confirmation
    from grandpa.skills.guides import remove_guide, user_dir

    folder = user_dir() / name
    if not (folder / "SKILL.md").is_file():
        raise click.ClickException(
            f"'{name}' is not a skill you added (only those can be removed)."
        )
    if not require_confirmation(
        f"Remove the skill '{name}'?", yes=yes, cancelled="Kept."
    ):
        return
    remove_guide(name)
    Console().print(f"Removed {name}.")


__all__ = ["skill"]
