from __future__ import annotations

import pytest

from grandpa.actions.browser_control import (
    BrowserContextStore,
    execute_browser_action,
    extract_dom_snapshot,
)


@pytest.fixture(autouse=True)
def _isolated_browser_db(tmp_path, monkeypatch):
    monkeypatch.setenv("GRANDPA_BROWSER_DB", str(tmp_path / "browser_context.db"))


def test_dom_extraction_redacts_password_inputs():
    html = """
    <html><body>
      <h1>Python Tutorials</h1>
      <a href="/watch?v=1">First video</a>
      <button>Play</button>
      <input type="password" name="secret">
      <input type="text" placeholder="Search">
    </body></html>
    """

    context = extract_dom_snapshot(html, title="YouTube", url="https://youtube.com")

    assert context.supported is True
    assert context.headings == ("Python Tutorials",)
    assert context.links[0]["text"] == "First video"
    assert context.buttons == ("Play",)
    assert context.inputs == ({"label": "Search", "type": "text"},)














def test_the_deleted_stubs_are_unsupported_rather_than_asked_about():
    """click, focus_search, reload, form_fill and download are gone.

    Each used to answer "requires_confirmation" and then complete nothing, so a
    person could agree to an action that never happened. Being told it is not
    supported is the honest answer, and it is what an unknown action already
    got.
    """
    for action, target in (
        ("click", "first video"),
        ("click", "checkout payment button"),
        ("focus_search", "visible"),
        ("reload", "visible"),
        ("form_fill", "search=python"),
        ("form_fill", "password=hunter2"),
        ("download", "visible link"),
    ):
        result = execute_browser_action(action, target)

        assert result.status == "unsupported", f"{action} still has a branch"


def test_browser_context_store_records_recent_activity(tmp_path):
    store = BrowserContextStore(tmp_path / "browser.db")

    store.record("search", title="Search", url="https://example.test", query="python")

    recent = store.recent()
    assert recent[0]["action"] == "search"
    assert recent[0]["query"] == "python"












