"""``grandpa config``: see the settings in use and change one.

``config show`` prints what Grandpa is actually using (file values on top of
the defaults); ``show toml`` and ``show json`` print the file itself;
``show hardware`` prints what was detected. ``config set`` writes one value,
keeping the rest of the file, its comments and its order as they were.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import fields, is_dataclass
from pathlib import Path
from typing import Any, Optional

import click
import httpx
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

_err = Console(stderr=True)


def _config_path(path: Optional[str]) -> Path:
    from grandpa.core.config import DEFAULT_CONFIG_PATH

    if path:
        return Path(path)
    return Path(os.environ.get("GRANDPA_CONFIG", DEFAULT_CONFIG_PATH))


def _plain(value: Any) -> Any:
    """A settings object as plain JSON data."""
    if is_dataclass(value):
        return {f.name: _plain(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _print_json(data: Any) -> None:
    Console().print_json(json.dumps(data, indent=2, default=str))


def _no_file(path: Path) -> None:
    """Say the file is missing and show what ``grandpa init --full`` writes."""
    from grandpa.core.config import detect_hardware, generate_default_toml

    _err.print(f"[yellow]Config file not found: {path}[/yellow]")
    _err.print("[dim]`grandpa init` writes one for this PC. It would look like:[/dim]")
    template = generate_default_toml(detect_hardware())
    _err.print(Panel(Syntax(template, "toml", line_numbers=True), border_style="dim"))


def _hardware_table() -> None:
    from grandpa.core.config import detect_hardware, recommend_engine, recommend_model

    hw = detect_hardware()
    table = Table(title="Detected Hardware", header_style="cyan")
    table.add_column("Part", style="green")
    table.add_column("Value")
    table.add_row("System", hw.platform)
    table.add_row("CPU", f"{hw.cpu_brand} ({hw.cpu_count} cores)")
    table.add_row("RAM", f"{hw.ram_gb:.1f} GB")
    if hw.gpu:
        table.add_row(
            "GPU", f"{hw.gpu.name} ({hw.gpu.vram_gb:.1f} GB VRAM, x{hw.gpu.count})"
        )
    else:
        table.add_row("GPU", "none found")
    _err.print(table)
    engine = recommend_engine(hw)
    _err.print(f"\n[bold]Engine:[/bold] [cyan]{engine}[/cyan]")
    _err.print(
        f"[bold]Model for this PC:[/bold] [cyan]{recommend_model(hw, engine) or 'none'}[/cyan]"
    )


def _show_effective(path: Path, as_json: bool) -> None:
    from grandpa.core.config import load_config

    _err.print(f"[dim]Loading config from: {path}[/dim]")
    if not path.exists():
        _no_file(path)
        return
    cfg = load_config(path)
    if as_json:
        _print_json(_plain(cfg))
        return
    rows = (
        ("Engine", cfg.engine.default),
        ("Model", cfg.intelligence.default_model),
        ("Fallback model", cfg.intelligence.fallback_model or "none"),
        ("Temperature", cfg.intelligence.temperature),
        ("Max tokens", cfg.intelligence.max_tokens),
        ("Agent", cfg.agent.default_agent),
        ("Max turns", cfg.agent.max_turns),
        ("Actions offered", cfg.agent.tools or "all"),
        ("Memory in prompts", cfg.agent.context_from_memory),
        ("Chat may act", cfg.tools.chat_tool_loop),
        ("Local API", f"{cfg.server.host}:{cfg.server.port}"),
    )
    table = Table(title="Settings in use", header_style="cyan")
    table.add_column("Setting", style="green")
    table.add_column("Value", style="cyan")
    for name, value in rows:
        table.add_row(name, str(value))
    _err.print(table)
    _hardware_table()


def _guard(action) -> None:
    """Print an error instead of a traceback."""
    try:
        action()
    except Exception as exc:  # noqa: BLE001
        _err.print(f"[red]Error: {exc}[/red]")


_path_option = click.option("--path", "-p", default=None, help="Config file to read.")


@click.group()
def config() -> None:
    """Show and change Grandpa's settings (~/.grandpa/config.toml)."""


@config.group("show", invoke_without_command=True)
@_path_option
@click.option("--json", "as_json", is_flag=True, help="Print JSON.")
@click.pass_context
def show(ctx: click.Context, path: Optional[str], as_json: bool) -> None:
    """The settings in use (same as `config show loaded`)."""
    if ctx.invoked_subcommand is None:
        _guard(lambda: _show_effective(_config_path(path), as_json))


@show.command()
@_path_option
@click.option("--json", "as_json", is_flag=True, help="Print JSON.")
def loaded(path: Optional[str], as_json: bool) -> None:
    """The settings in use: the file's values on top of the defaults."""
    _guard(lambda: _show_effective(_config_path(path), as_json))


@show.command()
@_path_option
def toml(path: Optional[str]) -> None:
    """The config.toml file as written."""

    def run() -> None:
        target = _config_path(path)
        _err.print(f"[dim]Loading config from: {target}[/dim]")
        if not target.exists():
            _no_file(target)
            return
        text = target.read_text(encoding="utf-8-sig")
        _err.print(Panel(Syntax(text, "toml", line_numbers=True), title="Config File"))

    _guard(run)


@show.command("json")
@_path_option
def as_json(path: Optional[str]) -> None:
    """The config.toml file as JSON."""

    def run() -> None:
        try:
            import tomllib
        except ModuleNotFoundError:  # pragma: no cover
            import tomli as tomllib  # type: ignore[no-redef]

        target = _config_path(path)
        _err.print(f"[dim]Loading config from: {target}[/dim]")
        if not target.exists():
            _no_file(target)
            return
        _print_json(tomllib.loads(target.read_text(encoding="utf-8-sig")))

    _guard(run)


@show.command()
def hardware() -> None:
    """The detected CPU, RAM and GPU, and the model that fits them."""
    _guard(_hardware_table)


def _parse(value: str, kind: type) -> Any:
    """Turn the typed text into the setting's type."""
    if kind is bool:
        word = value.strip().lower()
        if word in {"true", "yes", "1", "on"}:
            return True
        if word in {"false", "no", "0", "off"}:
            return False
        raise ValueError(f"Invalid boolean value: {value!r} (use true or false)")
    if kind is int:
        return int(value)
    if kind is float:
        return float(value)
    if kind is list:
        return [part.strip() for part in value.split(",") if part.strip()]
    return value


def _say_if_reachable(url: str) -> None:
    try:
        status = int(httpx.get(url.rstrip("/") + "/", timeout=2.0).status_code)
    except Exception:  # noqa: BLE001
        _err.print(f"  [yellow]Warning: {url} is unreachable[/yellow] -- saved anyway.")
        return
    if status < 500:
        _err.print(f"  [green]Reachable[/green] ({url})")
    else:
        _err.print(
            f"  [yellow]Warning: {url} answered {status}[/yellow] -- saved anyway."
        )


@config.command("set")
@click.argument("key")
@click.argument("value")
def set_value(key: str, value: str) -> None:
    """Change one setting, e.g. `grandpa config set engine.ollama.host URL`."""
    import tomlkit

    from grandpa.core.config import DEFAULT_CONFIG_DIR, load_config, validate_config_key

    try:
        kind = validate_config_key(key)
    except ValueError as exc:
        _err.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1) from None
    try:
        typed = _parse(value, kind)
    except (TypeError, ValueError) as exc:
        _err.print(f"[red]Error:[/red] Cannot use {value!r} as {kind.__name__}: {exc}")
        raise SystemExit(1) from None

    path = Path(os.environ.get("GRANDPA_CONFIG", DEFAULT_CONFIG_DIR / "config.toml"))
    if path.exists():
        # utf-8-sig: Notepad and PowerShell may save a BOM, which tomlkit
        # would read as an empty key.
        doc = tomlkit.parse(path.read_text(encoding="utf-8-sig"))
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        doc = tomlkit.document()

    *tables, leaf = key.split(".")
    node = doc
    for table in tables:
        if table not in node:
            node.add(table, tomlkit.table())
        node = node[table]
    node[leaf] = typed
    path.write_text(tomlkit.dumps(doc), encoding="utf-8")
    load_config.cache_clear()

    _err.print(f"[green]Set[/green] {key} = {value!r}")
    if re.fullmatch(r"engine\.\w+\.host", key):
        _say_if_reachable(value)


__all__ = ["config"]
