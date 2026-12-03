"""``grandpa serve``: run Grandpa's local API on this PC.

Phones and the home-server node pair with it (``grandpa devices pair``) and
then send commands, voice and model requests to it. The API needs a key unless
``--no-auth`` is given, and never listens beyond this PC without one.
"""

from __future__ import annotations

import logging
import sys

import click
from rich.console import Console

logger = logging.getLogger(__name__)


def _pick_model(engine_name: str, engine, wanted: str) -> str:
    if wanted:
        return wanted
    try:
        models = list(engine.list_models())
    except Exception:  # noqa: BLE001
        models = []
    return models[0] if models else ""


@click.command()
@click.option("--host", default=None, help="Address to listen on (default: config).")
@click.option("--port", default=None, type=int, help="Port (default: config).")
@click.option("-e", "--engine", "engine_key", default=None, help="Model runtime.")
@click.option("-m", "--model", "model_name", default=None, help="Model to answer with.")
@click.option(
    "--no-auth",
    is_flag=True,
    help="No API key (this PC only; refused on a network address).",
)
def serve(
    host: str | None,
    port: int | None,
    engine_key: str | None,
    model_name: str | None,
    no_auth: bool,
) -> None:
    """Run Grandpa's local API (phones and the home server talk to it)."""
    console = Console(stderr=True)
    try:
        import uvicorn
    except ImportError:
        console.print(
            "Install the server parts first: [cyan]uv sync --extra server[/cyan]"
        )
        sys.exit(1)

    from grandpa.ai.engine import get_engine
    from grandpa.core.config import load_config
    from grandpa.core.server.access import refuse_open_lan_bind
    from grandpa.core.server.app import create_app
    from grandpa.core.server.keys import make_api_key, saved_api_key

    config = load_config()
    bind_host = host or config.server.host
    bind_port = port or config.server.port

    found = get_engine(config, engine_key)
    if found is None:
        console.print(
            "[red]No model runtime is running.[/red] Start Ollama, then try again."
        )
        sys.exit(1)
    engine_name, engine = found
    model = _pick_model(
        engine_name,
        engine,
        model_name or config.server.model or config.intelligence.default_model,
    )

    api_key = ""
    if not no_auth:
        api_key = saved_api_key(config)
        if not api_key:
            api_key, kept_in = make_api_key()
            console.print(
                "[green]Made an API key for this server.[/green]\n"
                f"  Kept in: {kept_in or 'nowhere (set GRANDPA_API_KEY to reuse it)'}"
            )
    try:
        refuse_open_lan_bind(bind_host, api_key)
    except SystemExit as exc:
        console.print(f"[red]{exc}[/red]")
        sys.exit(1)

    speech = None
    try:
        from grandpa.frontend.speech.pick import get_speech_backend

        speech = get_speech_backend(config)
    except Exception as exc:  # noqa: BLE001 - voice from phones is optional
        logger.debug("No speech backend: %s", exc)

    app = create_app(
        engine,
        model,
        config=config,
        speech_backend=speech,
        api_key=api_key,
        cors_origins=list(config.server.cors_origins or []),
    )
    console.print(
        f"[green]Grandpa API[/green] on [cyan]http://{bind_host}:{bind_port}[/cyan]\n"
        f"  Model:  {model or 'none'} ({engine_name})\n"
        f"  Key:    {'required' if api_key else 'off (this PC only)'}\n"
        f"  Voice:  {'on' if speech else 'off'}"
    )
    uvicorn.run(app, host=bind_host, port=bind_port, log_level="warning")


__all__ = ["serve"]
