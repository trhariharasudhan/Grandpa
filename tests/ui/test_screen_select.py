"""The orb's 'select on screen' (frontend/ui/screen_select.py)."""

from __future__ import annotations

import pytest

from grandpa.frontend.ui import screen_select

PIL = pytest.importorskip("PIL.Image")


def test_crop_uses_fractions_of_the_screen() -> None:
    image = PIL.new("RGB", (1000, 500))
    part = screen_select.crop_fraction(image, {"x": 0.1, "y": 0.2, "w": 0.5, "h": 0.4})
    assert part.size == (500, 200)


@pytest.mark.parametrize(
    "box",
    [
        {"x": 0, "y": 0, "w": 0.001, "h": 0.5},
        {"x": "0", "y": 0, "w": 1, "h": 1},
        {"x": True, "y": 0, "w": 1, "h": 1},
    ],
)
def test_bad_or_tiny_boxes_are_refused(box) -> None:
    with pytest.raises(ValueError):
        screen_select.crop_fraction(PIL.new("RGB", (1000, 500)), box)


def test_private_windows_are_refused(monkeypatch) -> None:
    monkeypatch.setattr(
        screen_select,
        "_capture",
        lambda: (PIL.new("RGB", (10, 10)), "Windows Security"),
    )
    result = screen_select.select_and_ask(webview_module=object())
    assert result["ok"] is False and "private" in result["text"]


def test_overlay_page_carries_the_capture() -> None:
    page = screen_select.overlay_html("data:image/jpeg;base64,AAAA")
    assert "data:image/jpeg;base64,AAAA" in page and "__IMAGE__" not in page
