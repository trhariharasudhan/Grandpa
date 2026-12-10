"""`grandpa orb-key`: the Ctrl+Alt+A listener (see frontend/ui/orb_hotkey.py)."""

from __future__ import annotations

import click


@click.command("orb-key")
def orb_key() -> None:
    """Listen for Ctrl+Alt+A to open and close the orb (runs until sign-out)."""
    from grandpa.frontend.ui.orb_hotkey import run

    raise SystemExit(run())


__all__ = ["orb_key"]
