"""Read-only Screen Vision v1."""

from grandpa.actions.screen.intents import handle_screen_command
from grandpa.actions.screen.service import ScreenVisionService

__all__ = ["ScreenVisionService", "handle_screen_command"]
