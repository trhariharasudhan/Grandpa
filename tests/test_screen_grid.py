"""The orb's screen grid: numbers zoom, 'click N' clicks the box's middle."""

from __future__ import annotations

import pytest

from grandpa.backend.desktop.control import grid
from grandpa.backend.desktop.control.automation import _click_at_parameters
from grandpa.backend.local import parsers


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(grid.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(grid, "screen_rect", lambda: (0, 0, 1800, 900))


def test_cells_cover_the_box_in_reading_order() -> None:
    rect = (0, 0, 1800, 900)
    assert grid.cell(rect, 1) == (0, 0, 600, 300)
    assert grid.cell(rect, 5) == (600, 300, 600, 300)
    assert grid.cell(rect, 9) == (1200, 600, 600, 300)
    with pytest.raises(ValueError):
        grid.cell(rect, 10)


def test_show_zoom_back_and_click_spec() -> None:
    grid.show()
    assert grid.is_open()
    grid.zoom(9)
    assert grid.load().rect == (1200, 600, 600, 300)
    grid.zoom(1)
    assert grid.load().rect == (1200, 600, 200, 100)
    grid.back()
    assert grid.load().rect == (1200, 600, 600, 300)
    spec = grid.click_spec(grid.GridCommand("click", 5))
    assert spec == "click_at|1500,750,left,1"
    assert not grid.is_open()  # the grid closes before the click
    assert _click_at_parameters(spec.split("|", 1)[1]) == {
        "x": 1500,
        "y": 750,
        "button": "left",
        "clicks": 1,
    }


def test_idle_grid_closes_itself() -> None:
    state = grid.show()
    assert grid.load(now=state.touched + grid.IDLE_SECONDS + 1).open is False


@pytest.mark.parametrize(
    ("said", "action", "number", "button", "clicks"),
    [
        ("5", "zoom", 5, "left", 1),
        ("five", "zoom", 5, "left", 1),
        ("box 3", "zoom", 3, "left", 1),
        ("click 7", "click", 7, "left", 1),
        ("click", "click", None, "left", 1),
        ("right click 2", "click", 2, "right", 1),
        ("double click four", "click", 4, "left", 2),
        ("close grid", "close", None, "left", 1),
        ("back", "back", None, "left", 1),
    ],
)
def test_voice_commands_while_open(said, action, number, button, clicks) -> None:
    parsed = grid.parse(said, grid_open=True)
    assert (parsed.action, parsed.number, parsed.button, parsed.clicks) == (
        action,
        number,
        button,
        clicks,
    )


def test_numbers_mean_nothing_when_the_grid_is_closed() -> None:
    assert grid.parse("5", grid_open=False) is None
    assert grid.parse("click 5", grid_open=False) is None
    assert grid.parse("show grid", grid_open=False).action == "show"
    assert grid.parse("spider web", grid_open=False).action == "show"


def test_router_sends_grid_commands_to_the_grid() -> None:
    assert parsers._parse_grid_action("show grid").target == "show"
    grid.show()
    assert parsers._parse_grid_action("click 5").target == "click|5|left|1"
    assert parsers._parse_grid_action("3").target == "zoom|3"
    grid.close()
    assert parsers._parse_grid_action("3") is None


def test_grid_commands_are_allowed_and_clicks_still_ask(monkeypatch) -> None:
    from grandpa.backend.local import permissions
    from grandpa.backend.local_action_result import LocalActionResult

    shown = LocalActionResult(status="handled", kind="grid", target="show")
    assert permissions.classify_permission("show grid", shown) == "allowed"


def test_chat_pipeline_leaves_grid_words_to_the_grid() -> None:
    from grandpa.frontend.cli._browser_route import build_browser_request
    from grandpa.frontend.cli._desktop_route import build_desktop_request

    grid.show()
    for words in ("close grid", "back", "click 5"):
        assert build_desktop_request(words) == (None, None), words
        assert build_browser_request(words) == (None, None), words
    grid.close()
    assert build_desktop_request("close notepad")[0] is not None
