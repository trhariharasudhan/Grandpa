"""`grandpa grid`: the screen grid overlay (see frontend/ui/screen_grid.py)."""

from __future__ import annotations

import click


@click.command("grid")
def grid() -> None:
    """Draw the screen grid while it is open (started by 'show grid')."""
    from grandpa.frontend.ui.screen_grid import run

    raise SystemExit(run())


__all__ = ["grid"]
