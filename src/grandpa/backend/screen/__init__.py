"""Read-only Screen Vision v1."""

from grandpa.backend.screen.intents import handle_screen_command
from grandpa.backend.screen.service import ScreenVisionService

__all__ = ["ScreenVisionService", "handle_screen_command"]
