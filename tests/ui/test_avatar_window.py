import pytest


@pytest.mark.parametrize(
    ("box", "expected"),
    [
        ((1400, 250, 340, 420), (1196, 250)),  # off the right edge: pulled left
        ((100, 700, 340, 420), (100, 444)),  # off the bottom: pulled up
        ((-50, -20, 340, 420), (0, 0)),  # off the top-left corner
        ((300, 200, 340, 420), (300, 200)),  # already inside: untouched
        ((10, 10, 2000, 2000), (0, 0)),  # bigger than the screen: corner shows
    ],
)
def test_the_panel_is_kept_on_screen(box, expected) -> None:
    from grandpa.frontend.ui.avatar_window import clamp_to_area

    assert clamp_to_area(box, (0, 0, 1536, 864)) == expected
