"""``grandpa memory``: what Grandpa remembers about you (list, show, change, forget)."""

from __future__ import annotations

import time
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from grandpa.database.core.models import redact_sensitive
from grandpa.database.core.service import MemoryService
from grandpa.frontend.cli._tty import require_confirmation

#: ``recall-test`` measures the personal memory chat uses
#: (memory_context), whose embeddings come from Ollama when it is reachable.
PERSONAL_RECALL_BACKEND = "personal"


@click.group()
def memory() -> None:
    """What Grandpa remembers about you."""


def _remove_scratch(folder: Path) -> None:
    for item in sorted(folder.rglob("*"), reverse=True):
        try:
            item.rmdir() if item.is_dir() else item.unlink()
        except OSError:
            pass
    try:
        folder.rmdir()
    except OSError:
        pass


@memory.command(name="recall-test")
@click.option(
    "--top-k",
    default=5,
    type=int,
    show_default=True,
    help="How many results a query may return.",
)
@click.option(
    "--json",
    "as_json",
    is_flag=True,
    help="Print the report as JSON for comparing runs.",
)
@click.option(
    "--misses",
    "show_misses",
    is_flag=True,
    help="List every question that did not find its fact.",
)
def recall_test_cmd(top_k: int, as_json: bool, show_misses: bool) -> None:
    """Measure what personal memory recalls, as a number.

    Stores a dozen facts, asks for each one back twice -- once reusing the
    stored wording and once deliberately avoiding it -- and reports how often
    the right fact comes back. Runs in under a second against a throwaway
    database, so it does not touch your real memory.

    Two numbers because they mean different things: a direct question failing
    is a defect, a paraphrase failing is what a keyword index does.
    """
    import json as json_module
    import tempfile

    from grandpa.database.core.recall_test import run_recall_test

    console = Console()
    key = PERSONAL_RECALL_BACKEND
    # A throwaway database: measuring recall must not add invented facts to
    # the real memory.
    scratch = tempfile.mkdtemp(prefix="grandpa-recall-")
    try:
        from grandpa.database.core.recall_test import PersonalMemoryAdapter

        store = PersonalMemoryAdapter(Path(scratch) / "personal_memory.db")
        embedding_model = store.embedding_model
        report = run_recall_test(store, top_k=top_k)
        close = getattr(store, "close", None)
        if callable(close):
            try:
                close()
            except Exception:  # noqa: BLE001 - a scratch store is being thrown away
                pass
    finally:
        _remove_scratch(Path(scratch))

    if as_json:
        click.echo(
            json_module.dumps(
                {
                    "backend": key,
                    "backend_class": report.backend,
                    "embedding_model": embedding_model or None,
                    "facts_stored": report.stored,
                    "queries": len(report.outcomes),
                    "overall": {
                        "recall_at_1": _round(report.recall_at_1()),
                        "recall_at_3": _round(report.recall_at_3()),
                        "mrr": _round(report.mrr()),
                    },
                    "direct": {
                        "recall_at_1": _round(report.recall_at_1("direct")),
                        "recall_at_3": _round(report.recall_at_3("direct")),
                        "mrr": _round(report.mrr("direct")),
                        "empty": report.empty_results("direct"),
                    },
                    "paraphrase": {
                        "recall_at_1": _round(report.recall_at_1("paraphrase")),
                        "recall_at_3": _round(report.recall_at_3("paraphrase")),
                        "mrr": _round(report.mrr("paraphrase")),
                        "empty": report.empty_results("paraphrase"),
                    },
                    "misses": [
                        {
                            "query": item.query,
                            "kind": item.kind,
                            "rank": item.rank,
                            "returned": item.returned,
                        }
                        for item in report.misses()
                    ],
                },
                indent=2,
            )
        )
        return

    table = Table(title=f"Memory recall - {key}")
    table.add_column("Questions")
    table.add_column("recall@1", justify="right")
    table.add_column("recall@3", justify="right")
    table.add_column("MRR", justify="right")
    table.add_column("no result", justify="right")
    for label, kind in (("direct wording", "direct"), ("paraphrased", "paraphrase")):
        table.add_row(
            f"{label} ({len(report.of_kind(kind))})",
            _percent(report.recall_at_1(kind)),
            _percent(report.recall_at_3(kind)),
            _percent(report.mrr(kind)),
            str(report.empty_results(kind)),
        )
    table.add_row(
        f"[bold]all ({len(report.outcomes)})[/bold]",
        f"[bold]{_percent(report.recall_at_1())}[/bold]",
        f"[bold]{_percent(report.recall_at_3())}[/bold]",
        f"[bold]{_percent(report.mrr())}[/bold]",
        f"[bold]{report.empty_results()}[/bold]",
    )
    console.print(table)
    console.print(f"[dim]{report.stored} facts stored, thrown away afterwards.[/dim]")
    if embedding_model:
        hint = (
            ""
            if embedding_model.startswith("ollama:")
            else " (Ollama embedding model unreachable: offline hash fallback)"
        )
        console.print(f"[dim]Embedding model: {embedding_model}{hint}[/dim]")
    console.print("")
    console.print(report.verdict())

    missed = report.misses()
    if missed and show_misses:
        console.print("")
        miss_table = Table(title="Questions that did not find their fact")
        miss_table.add_column("Kind")
        miss_table.add_column("Question")
        miss_table.add_column("Rank", justify="right")
        for item in missed:
            miss_table.add_row(
                item.kind, item.query, "none" if not item.rank else str(item.rank)
            )
        console.print(miss_table)
    elif missed:
        console.print(
            f"[dim]{len(missed)} question(s) missed. "
            f"`--misses` lists them, `--json` compares runs.[/dim]"
        )


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


def _percent(value: float | None) -> str:
    return "-" if value is None else f"{value * 100:.0f}%"


@memory.command(name="remember")
@click.argument("text")
@click.option(
    "--category",
    "-c",
    default="knowledge",
    type=click.Choice(["knowledge", "project", "preference", "session"]),
    help="Memory category",
)
@click.option("--key", "-k", default=None, help="Custom unique memory key")
@click.option("--project", "-p", default=None, help="Project name association")
def remember_cmd(
    text: str, category: str, key: str | None, project: str | None
) -> None:
    """Remember a new memory entry."""
    console = Console()
    svc = MemoryService.get_instance()
    try:
        item = svc.remember(
            content=text, category=category, key=key, project_name=project
        )  # type: ignore[arg-type]
        console.print("[green]Memory stored successfully![/green]")
        console.print(f"  ID       : [cyan]{item.id}[/cyan]")
        console.print(f"  Key      : [cyan]{item.key}[/cyan]")
        console.print(f"  Category : {item.category}")
        if item.project_name:
            console.print(f"  Project  : {item.project_name}")
        console.print(f"  Content  : {redact_sensitive(item.content)}")
    except Exception as exc:
        console.print(f"[red]Error storing memory:[/red] {exc}")


@memory.command(name="list")
@click.option("--category", "-c", default=None, help="Filter by memory category")
@click.option("--project", "-p", default=None, help="Filter by project name")
@click.option("--limit", "-n", default=50, type=int, help="Limit maximum items")
def list_cmd(category: str | None, project: str | None, limit: int) -> None:
    """List memory items."""
    console = Console()
    svc = MemoryService.get_instance()
    items = svc.list_memories(category=category, project_name=project, limit=limit)

    if not items:
        console.print("[yellow]No memory items found.[/yellow]")
        return

    table = Table(title="Stored Memories")
    table.add_column("ID", style="dim", width=12)
    table.add_column("Key", style="cyan")
    table.add_column("Category", width=12)
    table.add_column("Project", width=14)
    table.add_column("Content")

    for item in items:
        preview = redact_sensitive(item.content[:100]) + (
            "..." if len(item.content) > 100 else ""
        )
        table.add_row(
            item.id,
            item.key,
            item.category,
            item.project_name or "-",
            preview,
        )

    console.print(table)


@memory.command(name="show")
@click.argument("id_or_key")
def show_cmd(id_or_key: str) -> None:
    """Show details of a specific memory item."""
    console = Console()
    svc = MemoryService.get_instance()
    item = svc.recall(id_or_key)

    if not item:
        console.print(f"[yellow]Memory item '{id_or_key}' not found.[/yellow]")
        return

    console.print(f"[bold]Memory Details: {item.key}[/bold]")
    console.print(f"  ID          : {item.id}")
    console.print(f"  Key         : {item.key}")
    console.print(f"  Category    : {item.category}")
    console.print(f"  Project     : {item.project_name or 'N/A'}")
    console.print(f"  Confidence  : {item.confidence}")
    console.print(f"  Access Count: {item.access_count}")
    console.print(f"  Created At  : {time.ctime(item.created_at)}")
    console.print(f"  Updated At  : {time.ctime(item.updated_at)}")
    console.print(f"  Content     :\n{redact_sensitive(item.content)}")


@memory.command(name="update")
@click.argument("id_or_key")
@click.argument("text")
def update_cmd(id_or_key: str, text: str) -> None:
    """Update content of an existing memory item."""
    console = Console()
    svc = MemoryService.get_instance()
    try:
        updated = svc.update(id_or_key, content=text)
        if not updated:
            console.print(f"[yellow]Memory item '{id_or_key}' not found.[/yellow]")
            return
        console.print(
            f"[green]Memory item '{updated.key}' updated successfully.[/green]"
        )
    except Exception as exc:
        console.print(f"[red]Error updating memory:[/red] {exc}")


@memory.command(name="delete")
@click.argument("id_or_key")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt")
def delete_cmd(id_or_key: str, yes: bool) -> None:
    """Delete a memory item."""
    console = Console()
    if not require_confirmation(
        f"Are you sure you want to delete memory '{id_or_key}'?",
        yes=yes,
        cancelled="Memory deletion cancelled.",
    ):
        return

    svc = MemoryService.get_instance()
    success = svc.delete(id_or_key)
    if success:
        console.print(f"[green]Memory item '{id_or_key}' deleted.[/green]")
    else:
        console.print(f"[yellow]Memory item '{id_or_key}' not found.[/yellow]")


@memory.command(name="clear")
@click.option("--category", "-c", default=None, help="Category to clear")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt")
def clear_cmd(category: str | None, yes: bool) -> None:
    """Clear memories (requires confirmation)."""
    console = Console()
    target_desc = (
        f"all memories in category '{category}'" if category else "ALL stored memories"
    )
    if not require_confirmation(
        f"⚠ Are you sure you want to clear {target_desc}?",
        yes=yes,
        cancelled="Memory clear cancelled.",
    ):
        return

    svc = MemoryService.get_instance()
    count = svc.clear(category=category, confirm=True)
    console.print(f"[green]Cleared {count} memory items.[/green]")


@memory.command(name="preferences")
@click.option(
    "--set",
    "set_pair",
    nargs=2,
    metavar="KEY VALUE",
    help="Set preference key and value",
)
def preferences_cmd(set_pair: tuple[str, str] | None) -> None:
    """List or set user preferences."""
    console = Console()
    svc = MemoryService.get_instance()

    if set_pair:
        pkey, pval = set_pair
        svc.preferences.set_preference(pkey, pval)
        console.print(f"[green]Preference '{pkey}' set to '{pval}'.[/green]")
        return

    prefs = svc.preferences.list_all_preferences()
    table = Table(title="User Preferences")
    table.add_column("Preference Key", style="cyan")
    table.add_column("Value")

    for k, v in prefs.items():
        table.add_row(k, v)

    console.print(table)


@memory.command(name="projects")
def projects_cmd() -> None:
    """List tracked project memories."""
    console = Console()
    svc = MemoryService.get_instance()
    projects = svc.projects.list_projects()

    if not projects:
        console.print("[yellow]No tracked project memories found.[/yellow]")
        return

    table = Table(title="Tracked Projects")
    table.add_column("Project", style="cyan")
    table.add_column("Path")
    table.add_column("Latest Feature")
    table.add_column("Next Task")

    for p in projects:
        table.add_row(
            p.get("project_name", "-"),
            p.get("path") or "-",
            p.get("latest_feature") or "-",
            p.get("next_task") or "-",
        )

    console.print(table)


@memory.command(name="recent")
@click.option("--limit", "-n", default=10, type=int, help="Limit number of items")
def recent_cmd(limit: int) -> None:
    """Show recent memories across all categories."""
    console = Console()
    svc = MemoryService.get_instance()
    items = svc.list_memories(limit=limit)

    if not items:
        console.print("[yellow]No recent memory items found.[/yellow]")
        return

    table = Table(title="Recent Memories")
    table.add_column("Key", style="cyan")
    table.add_column("Category", width=12)
    table.add_column("Updated", width=20)
    table.add_column("Content")

    for item in items:
        preview = redact_sensitive(item.content[:80])
        table.add_row(
            item.key,
            item.category,
            time.ctime(item.updated_at),
            preview,
        )

    console.print(table)


@memory.command(name="relevant")
@click.argument("query")
@click.option("--project", "-p", default=None, help="Project name context")
def relevant_cmd(query: str, project: str | None) -> None:
    """Retrieve bounded relevant memories for a query context."""
    console = Console()
    svc = MemoryService.get_instance()
    items = svc.retrieve_relevant(query=query, project_name=project, limit=5)

    if not items:
        console.print(
            f"[yellow]No relevant memory items found for query '{query}'.[/yellow]"
        )
        return

    table = Table(title=f"Relevant Memories for '{query}'")
    table.add_column("Key", style="cyan")
    table.add_column("Category", width=12)
    table.add_column("Content")

    for item in items:
        table.add_row(item.key, item.category, redact_sensitive(item.content[:100]))

    console.print(table)


@memory.command(name="project")
@click.argument("name")
def project_cmd(name: str) -> None:
    """Show project-specific memory details."""
    console = Console()
    svc = MemoryService.get_instance()

    clean_name = name.strip().lower().replace(" ", "_")
    items = svc.list_memories(category="project", project_name=name, limit=100)

    if not items:
        # Fallback to key-prefix search
        all_proj_items = svc.list_memories(category="project", limit=100)
        items = [
            item
            for item in all_proj_items
            if (item.project_name and item.project_name.lower() == name.lower())
            or item.key.startswith(f"proj_{clean_name}")
        ]

    if not items:
        console.print(f"[yellow]No memory found for project '{name}'.[/yellow]")
        return

    summary_val = "N/A"
    path_val = "N/A"
    feature_val = "N/A"
    commit_val = "N/A"
    next_task_val = "N/A"
    failed_plan_val = "N/A"

    for item in items:
        k = item.key.lower()
        content = item.content
        meta = item.metadata or {}

        # Set values from metadata if they exist
        if meta.get("project_path"):
            path_val = meta["project_path"]
        if meta.get("latest_feature"):
            feature_val = meta["latest_feature"]
        if meta.get("latest_commit"):
            commit_val = meta["latest_commit"]
        if meta.get("next_task"):
            next_task_val = meta["next_task"]
        if meta.get("last_failed_plan"):
            failed_plan_val = meta["last_failed_plan"]

        # Check explicit keys or suffixes
        if k == "project_path" or k.endswith("_path") or k.endswith("_project_path"):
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
        elif k == "last_failed_plan" or k.endswith("_last_failed_plan"):
            failed_plan_val = content
        elif (
            k == f"proj_{clean_name}_summary"
            or k == "summary"
            or k.endswith("_summary")
        ):
            summary_val = content
        else:
            if summary_val == "N/A":
                summary_val = content

    console.print(f"[bold]Project Memory: {name}[/bold]")
    console.print(f"  Summary       : {summary_val}")
    console.print(f"  Path          : {path_val}")
    console.print(f"  Latest Feature: {feature_val}")
    console.print(f"  Latest Commit : {commit_val}")
    console.print(f"  Next Task     : {next_task_val}")
    console.print(f"  Failed Plan   : {failed_plan_val}")


@memory.command(name="explain")
@click.argument("query")
@click.option("--project", "-p", default=None, help="Project name context")
def explain_cmd(query: str, project: str | None) -> None:
    """Explain why memories were matched and ranked for a query."""
    console = Console()
    svc = MemoryService.get_instance()
    explanation = svc.explain_retrieval(query, project_name=project)

    console.print(f"[bold]Memory Retrieval Explanation for '{query}'[/bold]")
    console.print(f"  Matched Count : {explanation['matched_count']}")

    for match in explanation["matches"]:
        console.print(f"\n  • Key: [cyan]{match['key']}[/cyan] ({match['category']})")
        console.print(f"    Reasons : {', '.join(match['reasons'])}")
        console.print(f"    Preview : {match['content_preview']}")


@memory.command(name="session")
@click.argument("action", type=click.Choice(["status", "clear", "promote"]))
@click.argument("key", required=False)
def session_cmd(action: str, key: str | None) -> None:
    """Manage short-term session memory."""
    console = Console()
    svc = MemoryService.get_instance()

    if action == "status":
        memories = svc.short_term.get_session_memories()
        enabled = svc.session_memory_enabled()
        console.print(
            f"[bold]Session Memory Status:[/bold] {'[green]ENABLED[/green]' if enabled else '[red]DISABLED[/red]'}"
        )
        console.print(f"  Buffered Items : {len(memories)}")
        for m in memories:
            console.print(f"  - [{m.key}] {redact_sensitive(m.content[:80])}")

    elif action == "clear":
        svc.short_term.clear()
        console.print("[green]Session memory cleared.[/green]")

    elif action == "promote":
        if not key:
            console.print(
                "[yellow]Please specify a key to promote from session memory.[/yellow]"
            )
            return
        promoted = svc.short_term.promote(key, svc.store)
        if promoted:
            console.print(
                f"[green]Session memory '{key}' promoted to long-term knowledge.[/green]"
            )
        else:
            console.print(
                f"[yellow]Key '{key}' not found in current session memory.[/yellow]"
            )


@memory.command(name="disable")
def disable_cmd() -> None:
    """Disable memory retrieval for current session."""
    console = Console()
    svc = MemoryService.get_instance()
    svc.set_session_memory_enabled(False)
    console.print("[yellow]Memory retrieval DISABLED for current session.[/yellow]")


@memory.command(name="enable")
def enable_cmd() -> None:
    """Enable memory retrieval for current session."""
    console = Console()
    svc = MemoryService.get_instance()
    svc.set_session_memory_enabled(True)
    console.print("[green]Memory retrieval ENABLED for current session.[/green]")
