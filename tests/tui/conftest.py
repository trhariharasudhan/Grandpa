import pytest

from grandpa.frontend.tui.app import GrandpaApp


@pytest.fixture(autouse=True)
def _no_name_question(monkeypatch):
    """Tests type messages straight away; the first-start name question
    (shown when no name is saved, as on a fresh test home) would take them."""
    monkeypatch.setattr(GrandpaApp, "ask_for_name", False)
