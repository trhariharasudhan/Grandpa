"""The native orb ring: smooth edges, a clickable centre, breathing per state."""

from __future__ import annotations

import pytest

from grandpa.frontend.ui import ring_native
from grandpa.frontend.ui.avatar_states import AvatarState

pytestmark = pytest.mark.core


def test_every_avatar_state_has_a_motion():
    assert {str(state) for state in AvatarState} <= set(ring_native.MOTION)


def test_busy_states_breathe_faster_than_resting():
    idle = ring_native.MOTION["idle"].period
    for busy in ("thinking", "listening", "speaking", "working"):
        assert ring_native.MOTION[busy].period < idle


def test_breath_moves_between_its_limits():
    motion = ring_native.MOTION["idle"]
    low = ring_native.breath("idle", 0.0)
    high = ring_native.breath("idle", motion.period / 2)
    assert low[0] == pytest.approx(motion.low)
    assert high[0] == pytest.approx(motion.high)
    assert low[1] < high[1] == pytest.approx(1.0)


def test_frame_has_soft_edges_not_just_on_and_off():
    frame = ring_native.render_frame(60, "idle", 2.1)
    alphas = set(frame.getchannel("A").tobytes())
    # A colour key gives only 0 and 255; anti-aliasing gives the steps between.
    assert len([a for a in alphas if 10 < a < 245]) > 10


def test_centre_is_invisible_but_still_takes_clicks():
    frame = ring_native.render_frame(60, "idle", 0.0)
    centre_alpha = frame.getpixel((30, 30))[3]
    corner_alpha = frame.getpixel((0, 0))[3]
    assert 0 < centre_alpha <= 3  # Windows hit-tests alpha > 0
    assert corner_alpha == 0  # outside the ring, clicks pass through


@pytest.mark.parametrize("state", ["thinking", "listening", "working", "done", "error"])
def test_state_colour_shows_on_the_ring(state):
    from grandpa.frontend.ui import palette
    from grandpa.frontend.ui.avatar_states import STATE_COLOURS, AvatarState

    motion = ring_native.MOTION[state]
    frame = ring_native.render_frame(60, state, motion.period / 2)
    want = palette.rgb(STATE_COLOURS[AvatarState(state)])
    raw = frame.tobytes()
    pixels = [tuple(raw[i : i + 4]) for i in range(0, len(raw), 4)]
    strongest = max(pixels, key=lambda p: p[3])
    assert all(abs(a - b) < 40 for a, b in zip(strongest[:3], want))


def test_unread_dot_appears():
    plain = ring_native.render_frame(60, "idle", 0.0)
    marked = ring_native.render_frame(60, "idle", 0.0, unread=True)
    assert plain.tobytes() != marked.tobytes()


def test_premultiplied_pixels_are_bgra_and_scaled_by_alpha():
    from PIL import Image

    image = Image.new("RGBA", (1, 1), (200, 100, 50, 128))
    blue, green, red, alpha = ring_native.premultiplied_bgra(image)
    assert alpha == 128
    assert (red, green, blue) == (100, 50, 25)


def test_position_round_trips_under_grandpa_home(tmp_path, monkeypatch):
    monkeypatch.setenv("GRANDPA_HOME", str(tmp_path))
    assert ring_native.load_position() is None
    ring_native.save_position(1200, 640)
    assert ring_native.load_position() == (1200, 640)


def test_window_does_not_start_off_windows(monkeypatch):
    monkeypatch.setattr("sys.platform", "linux")
    assert ring_native.RingWindow().start() is False


AREA = (0, 0, 1920, 1032)
PANEL = (425, 525)


def test_panel_opens_up_and_left_from_a_ring_bottom_right():
    x, y = ring_native.panel_origin((1800, 900, 1860, 960), PANEL, AREA)
    assert (x + PANEL[0], y + PANEL[1]) == (1860, 960)


def test_panel_opens_down_and_right_from_a_ring_top_left():
    assert ring_native.panel_origin((100, 80, 160, 140), PANEL, AREA) == (100, 80)


def test_panel_always_stays_inside_the_work_area():
    x, y = ring_native.panel_origin((1890, 1000, 1950, 1060), PANEL, AREA)
    assert 0 <= x <= AREA[2] - PANEL[0] and 0 <= y <= AREA[3] - PANEL[1]


def test_the_ring_shown_while_loading_is_the_one_the_window_keeps(monkeypatch):
    """One ring only: a second one would grab the panel key and ignore it."""
    from grandpa.frontend.ui import avatar_window

    early = object()
    seen = {}

    def fake_start(api, server=None, ring=None):
        seen["ring"] = ring
        return None

    monkeypatch.setattr(avatar_window, "start_native_ring", fake_start)
    monkeypatch.setattr(avatar_window, "webview_module_is_real", lambda _m: True)

    class Events:
        def __init__(self):
            self.loaded = self
            self.shown = self

        def __iadd__(self, _f):
            return self

    class Window:
        events = Events()

    class Webview:
        def create_window(self, *a, **k):
            return Window()

        def start(self, **k):
            return None

    avatar_window.run_window("ws://x", webview_module=Webview(), tray=False, ring=early)
    assert seen["ring"] is early
