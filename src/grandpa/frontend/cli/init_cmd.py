"""``grandpa init``: look at this PC, write ``~/.grandpa/config.toml``, and
offer to download the model that fits it."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import click
import httpx
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel

from grandpa.core.config import (
    DEFAULT_CONFIG_DIR,
    DEFAULT_CONFIG_PATH,
    HardwareInfo,
    _available_memory_gb,
    detect_hardware,
    estimated_download_gb,
    generate_default_toml,
    generate_minimal_toml,
    recommend_model,
)
from grandpa.frontend.cli.model import find_model_spec, ollama_pull

ENGINES = ["ollama"]
"""``--engine`` choices. Grandpa runs local models through Ollama."""


def _next_steps_text(engine: str, model: str = "") -> str:
    """What to do after the file is written."""
    from grandpa.core.platform_hints import ollama_installer

    return (
        "Next steps:\n\n"
        "  1. Install and start Ollama:\n"
        f"     {ollama_installer()}\n"
        "     ollama serve\n\n"
        "  2. Pull a model:\n"
        f"     ollama pull {model or 'odin-mini:latest'}\n\n"
        "  3. Try it:\n"
        "     grandpa chat\n\n"
        "  `grandpa doctor` checks the whole setup."
    )


def _show_hardware(console: Console, hw: HardwareInfo) -> None:
    console.print("[bold]This PC[/bold]")
    console.print(f"  System : {hw.platform}")
    console.print(f"  CPU    : {hw.cpu_brand} ({hw.cpu_count} cores)")
    console.print(f"  RAM    : {hw.ram_gb} GB")
    if hw.gpu:
        console.print(
            f"  GPU    : {hw.gpu.name} ({hw.gpu.vram_gb} GB VRAM, x{hw.gpu.count})"
        )
    else:
        console.print("  GPU    : none found")


def _check_host(console: Console, host: str) -> None:
    """Say whether a remote Ollama answers; the file is written either way."""
    try:
        status = int(httpx.get(host.rstrip("/") + "/", timeout=2.0).status_code)
    except Exception:  # noqa: BLE001
        console.print(
            f"  [yellow]Warning: {host} is unreachable[/yellow] -- writing the config anyway."
        )
        return
    if status < 500:
        console.print(f"  [green]Reachable[/green] ({host})")
    else:
        console.print(
            f"  [yellow]{host} answered {status}[/yellow] -- writing the config anyway."
        )


def _offer_model(console: Console, hw: HardwareInfo, model: str, ask: bool) -> None:
    if not model:
        console.print(
            "\n  [yellow]This PC does not have enough free memory for a local model.[/yellow]"
        )
        return
    spec = find_model_spec(model)
    size_gb = estimated_download_gb(spec.parameter_count_b) if spec else 0.0
    console.print(
        f"\n  [bold]Model for this PC:[/bold] {model} (~{size_gb:.1f} GB)"
        f"  [dim]({_available_memory_gb(hw):.0f} GB memory free for it)[/dim]"
    )
    if not (ask and spec):
        return
    if click.confirm(f"  Download {model} now?", default=True):
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        ollama_pull(host, model, console)
    else:
        console.print(f"\n  Later: [bold]grandpa model pull {model}[/bold]")


@click.command()
@click.option("--force", is_flag=True, help="Replace an existing config.toml.")
@click.option(
    "--config",
    type=click.Path(exists=True, path_type=Path),
    help="Copy this file instead of generating one.",
)
@click.option(
    "--full",
    "full_config",
    is_flag=True,
    help="Write every setting, not just the basics.",
)
@click.option(
    "--engine",
    type=click.Choice(ENGINES, case_sensitive=False),
    default="ollama",
    show_default=True,
    help="Engine to use.",
)
@click.option("--no-download", is_flag=True, help="Do not offer to download the model.")
@click.option(
    "--host",
    default=None,
    help="Ollama on another machine, e.g. http://192.168.1.50:11434.",
)
@click.option(
    "--from-bare-grandpa",
    is_flag=True,
    hidden=True,
    help="Run without questions (first start).",
)
def init(
    force: bool,
    config: Optional[Path],
    full_config: bool = False,
    engine: str = "ollama",
    no_download: bool = False,
    host: Optional[str] = None,
    from_bare_grandpa: bool = False,
) -> None:
    """Look at this PC and write ~/.grandpa/config.toml."""
    console = Console()
    if DEFAULT_CONFIG_PATH.exists() and not force:
        console.print(f"[yellow]{DEFAULT_CONFIG_PATH} already exists.[/yellow]")
        console.print("Add [bold]--force[/bold] to replace it.")
        raise SystemExit(1)

    hw = detect_hardware()
    _show_hardware(console, hw)
    if host:
        console.print()
        _check_host(console, host)

    if config is not None:
        text = config.read_text(encoding="utf-8")
    elif full_config:
        text = generate_default_toml(hw, engine=engine, host=host)
    else:
        text = generate_minimal_toml(hw, engine=engine, host=host)

    DEFAULT_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    DEFAULT_CONFIG_PATH.write_text(text, encoding="utf-8")
    console.print()
    console.print(
        Panel(escape(text), title=str(DEFAULT_CONFIG_PATH), border_style="green")
    )
    console.print("[green]Config written.[/green]")

    model = recommend_model(hw, engine)
    _offer_model(console, hw, model, ask=not (no_download or from_bare_grandpa))

    console.print()
    console.print(
        Panel(
            _next_steps_text(engine, model),
            title="Getting Started",
            border_style="cyan",
        )
    )
