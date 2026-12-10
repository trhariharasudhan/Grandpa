"""A1: `grandpa avatar` -- states, the socket, and the page contract.

The controller is driven with a fake bridge, so no model and no action runs.
The server is real (websockets on 127.0.0.1) because the token check and the
inbound filter are the security of this window and a mock would prove nothing.
The window itself (pywebview / WebView2) is Windows-only and is exercised by
substitution: a fake ``webview`` module records what would have been opened.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from grandpa.core.events import EventBus, EventType
from grandpa.frontend.ui.avatar_controller import AvatarController, state_for_reply
from grandpa.frontend.ui.avatar_states import (
    MAX_INBOUND_TEXT,
    STATE_COLOURS,
    AvatarState,
    ChatMessage,
    StateMessage,
    encode,
    parse_inbound,
)
from grandpa.frontend.ui.avatar_window import (
    COLLAPSED,
    EXPANDED,
    INDEX,
    WEB_DIR,
    WindowApi,
    connect_script,
    run_window,
)

pytestmark = pytest.mark.core


@dataclass
class Reply:
    text: str = "ok"
    status: str = "ok"
    failed: bool = False
    kind: str | None = None


class FakeBridge:
    def __init__(self, *replies: Reply, during=None):
        self.replies = list(replies)
        self.sent: list[str] = []
        self.during = during

    def send(self, text: str) -> Reply:
        self.sent.append(text)
        if self.during is not None:
            self.during()
        return self.replies.pop(0) if self.replies else Reply()

    def transcribe(self, audio):  # pragma: no cover - not used by the avatar
        raise NotImplementedError


def _states(published) -> list[str]:
    return [str(m.state) for m in published if isinstance(m, StateMessage)]


# --- the state contract -------------------------------------------------------


def test_the_eight_states_from_the_spec() -> None:
    assert {str(s) for s in AvatarState} == {
        "idle",
        "listening",
        "thinking",
        "speaking",
        "working",
        "done",
        "error",
        "confirm",
    }


def test_every_state_has_a_colour_from_the_bubble_palette() -> None:
    from grandpa.frontend.ui import palette

    assert set(STATE_COLOURS) == set(AvatarState)
    assert STATE_COLOURS[AvatarState.ERROR] == palette.RED_ERROR
    assert STATE_COLOURS[AvatarState.WORKING] == palette.PURPLE_EXECUTING


def test_a_state_message_is_self_describing_json() -> None:
    data = json.loads(encode(StateMessage(AvatarState.WORKING, action="volume_set")))
    assert data["type"] == "state"
    assert data["state"] == "working"
    assert data["action"] == "volume_set"
    assert data["label"] == "Working..."
    assert data["colour"].startswith("#")


@pytest.mark.parametrize(
    ("reply", "state"),
    [
        (Reply("Lock the screen?", status="requires_confirmation"), "confirm"),
        (Reply("Lock the screen?", status="needs_confirmation"), "confirm"),
        (Reply("No.", status="blocked", failed=True), "error"),
        (Reply("Volume is 30.", status="handled", kind="pc_control"), "done"),
        (Reply("Hello!", status="ok", kind="assistant"), "idle"),
    ],
)
def test_the_resting_state_comes_from_the_status_not_the_words(reply, state) -> None:
    assert str(state_for_reply(reply).state) == state


# --- the controller -----------------------------------------------------------


def test_a_request_goes_thinking_then_rests_and_both_lines_are_shown() -> None:
    published: list = []
    controller = AvatarController(FakeBridge(Reply("It is 10:52.")), published.append)

    assert controller.submit("what time is it") is True

    assert _states(published) == ["thinking", "idle"]
    chat = [(m.role, m.text) for m in published if isinstance(m, ChatMessage)]
    assert chat == [("user", "what time is it"), ("grandpa", "It is 10:52.")]


def test_a_confirmation_shows_the_question_and_yes_is_just_text() -> None:
    published: list = []
    bridge = FakeBridge(
        Reply("Lock the screen now?", status="requires_confirmation"),
        Reply("Locked.", status="handled", kind="pc_control"),
    )
    controller = AvatarController(bridge, published.append)

    controller.submit("lock the screen")
    assert controller.state.state is AvatarState.CONFIRM
    assert controller.state.question == "Lock the screen now?"

    controller.submit("yes")
    assert bridge.sent == ["lock the screen", "yes"]
    assert controller.state.state is AvatarState.DONE


def test_an_action_announcement_shows_working_with_its_name() -> None:
    bus = EventBus()
    published: list = []

    def announce() -> None:
        bus.publish(EventType.TOOL_CALL_START, {"action": "volume_set"})
        bus.publish(EventType.TOOL_CALL_END, {"action": "volume_set"})

    controller = AvatarController(
        FakeBridge(
            Reply("Set to 30.", status="handled", kind="pc_control"), during=announce
        ),
        published.append,
        bus=bus,
    )
    assert controller.watch_actions()
    controller.submit("set volume to 30")

    assert _states(published) == ["thinking", "working", "thinking", "done"]
    working = [m for m in published if isinstance(m, StateMessage)][1]
    assert working.action == "volume_set"
    controller.unwatch_actions()


def test_an_action_from_elsewhere_does_not_move_an_idle_orb() -> None:
    bus = EventBus()
    published: list = []
    controller = AvatarController(FakeBridge(), published.append, bus=bus)
    controller.watch_actions()

    bus.publish(EventType.TOOL_CALL_START, {"action": "notes_list"})

    assert _states(published) == []
    controller.unwatch_actions()


def test_one_request_at_a_time() -> None:
    gate = threading.Event()
    published: list = []
    controller = AvatarController(FakeBridge(during=gate.wait), published.append)

    worker = threading.Thread(target=controller.submit, args=("first",))
    worker.start()
    while not controller.busy:
        time.sleep(0.01)
    assert controller.submit("second") is False
    gate.set()
    worker.join(5)
    assert [
        m.text for m in published if isinstance(m, ChatMessage) and m.role == "user"
    ] == ["first"]


def test_a_bridge_that_raises_is_an_error_state_not_a_crash() -> None:
    class Boom(FakeBridge):
        def send(self, text):
            raise RuntimeError("model gone")

    published: list = []
    controller = AvatarController(Boom(), published.append)
    controller.submit("hello")
    assert controller.state.state is AvatarState.ERROR


def test_a_new_page_gets_the_conversation_then_the_state() -> None:
    controller = AvatarController(FakeBridge(Reply("hi")), lambda _m: None)
    controller.submit("hello")
    snap = controller.snapshot()
    assert [type(m).__name__ for m in snap] == [
        "ChatMessage",
        "ChatMessage",
        "StateMessage",
    ]


# --- what the page may send ---------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        json.dumps({"type": "run", "action": "system_shutdown"}),
        json.dumps({"type": "send"}),
        json.dumps({"type": "send", "text": 42}),
        json.dumps({"type": "send", "text": "   "}),
        json.dumps({"type": "send", "text": "x" * (MAX_INBOUND_TEXT + 1)}),
        json.dumps(["send", "hi"]),
        b"\xff\xfe",
    ],
)
def test_anything_but_a_send_line_is_dropped(raw) -> None:
    assert parse_inbound(raw) is None


def test_a_send_line_is_accepted_trimmed() -> None:
    assert parse_inbound(json.dumps({"type": "send", "text": "  hi  "})) == (
        "send",
        "hi",
    )


# --- the real socket ----------------------------------------------------------

websockets = pytest.importorskip("websockets")


@pytest.fixture
def running():
    from grandpa.frontend.cli.avatar_cmd import build

    bridge = FakeBridge(Reply("It is 10:52."))
    controller, server = build(bridge)
    server.start()
    yield controller, server, bridge
    server.stop()


def _recv_until(ws, predicate, timeout: float = 5.0) -> list[dict]:
    seen: list[dict] = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        data = json.loads(ws.recv(timeout=deadline - time.monotonic()))
        seen.append(data)
        if predicate(data):
            return seen
    raise AssertionError(f"never saw it; got {seen}")


def test_it_binds_loopback_only(running) -> None:
    _controller, server, _bridge = running
    assert server.url.startswith("ws://127.0.0.1:")
    sock = server._server.sockets[0]
    assert sock.getsockname()[0] == "127.0.0.1"


def test_without_the_token_the_handshake_is_refused(running) -> None:
    from websockets.exceptions import InvalidStatus
    from websockets.sync.client import connect

    _controller, server, bridge = running
    for url in (
        f"ws://127.0.0.1:{server.port}/avatar",
        f"ws://127.0.0.1:{server.port}/avatar?token=wrong",
    ):
        with pytest.raises(InvalidStatus):
            connect(url, open_timeout=3).close()
    assert bridge.sent == []


def test_a_page_with_the_token_chats_and_sees_states(running) -> None:
    from websockets.sync.client import connect

    _controller, server, bridge = running
    with connect(server.url, open_timeout=3) as ws:
        first = json.loads(ws.recv(timeout=3))
        assert first == {**first, "type": "state", "state": "idle"}

        ws.send(json.dumps({"type": "run", "action": "system_shutdown"}))
        ws.send(json.dumps({"type": "send", "text": "what time is it"}))
        seen = _recv_until(
            ws, lambda d: d.get("type") == "state" and d["state"] == "idle"
        )

    assert bridge.sent == ["what time is it"]
    assert [d["state"] for d in seen if d["type"] == "state"] == ["thinking", "idle"]
    assert {"type": "chat", "role": "grandpa", "text": "It is 10:52."}.items() <= next(
        d for d in seen if d.get("role") == "grandpa"
    ).items()


# --- the page and the window --------------------------------------------------


def test_the_orb_and_the_app_share_one_icon_set() -> None:
    from grandpa.frontend.app.window import WEB_DIR as APP_WEB

    assert (WEB_DIR / "icons.js").read_text(encoding="utf-8") == (
        APP_WEB / "icons.js"
    ).read_text(encoding="utf-8")


def test_no_emoji_in_the_pages() -> None:
    """Captain's rule: line icons, never emoji."""
    from grandpa.frontend.app.window import WEB_DIR as APP_WEB

    for folder in (WEB_DIR, APP_WEB):
        for path in folder.glob("*.*"):
            if path.suffix not in {".html", ".js", ".css"}:
                continue
            text = path.read_text(encoding="utf-8")
            found = [
                c
                for c in text
                if 0x1F300 <= ord(c) <= 0x1FAFF or 0x2600 <= ord(c) <= 0x27BF
            ]
            assert not found, f"{path.name}: {found[:5]}"


def test_hold_to_talk_records_while_held_and_routes_the_words() -> None:
    from grandpa.frontend.cli.avatar_cmd import HoldToTalk

    class Probe:
        def __init__(self):
            self.down = 0

        def is_down(self, _key):
            self.down += 1
            return self.down <= 3  # held for a few polls, then released

    class Audio:
        captured_frame_count = 100

    class Capture:
        def capture(self, stop_event=None):
            stop_event.wait(2)
            return Audio()

    class Bridge:
        def transcribe(self, audio):
            return "open notepad"

    heard: list = []

    class Controller:
        def talk(self, listener):
            heard.append(listener())
            return True

    hold = HoldToTalk(Controller(), Bridge(), probe=Probe(), capture_factory=Capture)
    clock = iter(range(0, 10_000))
    session = hold._session(Capture())
    session.clock = lambda: next(clock) * 0.1  # each poll is 0.1 s
    session.sleep = lambda _s: None
    hold._session = lambda capture: session
    assert hold.listen_while_held() == "open notepad"


def test_the_page_ships_with_the_package() -> None:
    for name in ("index.html", "avatar.js", "avatar.css", "ring.js"):
        assert (WEB_DIR / name).is_file(), name


def test_the_page_loads_nothing_from_the_internet() -> None:
    text = "".join(
        path.read_text(encoding="utf-8")
        for path in sorted(WEB_DIR.rglob("*"))
        # three.js's own comments cite URLs; it is checksum-pinned instead
        # (tests/ui/test_avatar_character.py), and the CSP below binds it too.
        if path.is_file() and "vendor" not in path.relative_to(WEB_DIR).parts
    )
    # The SVG namespace is a name, not an address anything is fetched from.
    text = text.replace("http://www.w3.org/2000/svg", "")
    assert "http://" not in text.replace("http://127.0.0.1", "")
    assert "https://" not in text
    html = INDEX.read_text(encoding="utf-8")
    assert "default-src 'none'" in html
    assert "connect-src ws://127.0.0.1:*" in html


def test_the_shader_ring_keeps_to_its_budget() -> None:
    """A2's budget, as written in ring.js. Measured in Chromium: idle 20 fps,
    thinking 30 fps, 0 frames while hidden (see the PR)."""
    ring = (WEB_DIR / "ring.js").read_text(encoding="utf-8")
    assert "const FRAME_MS = 1000 / 30;" in ring
    assert "const RESTING_FRAME_MS = 1000 / 20;" in ring
    assert "visibilitychange" in ring and "document.hidden" in ring
    assert "const MAX_DPR = 2;" in ring
    assert 'powerPreference: "low-power"' in ring
    # every state the server can send has its own motion
    for state in AvatarState:
        assert f"    {state}:" in ring, state


def test_the_shader_ring_loads_before_the_page_script_and_falls_back() -> None:
    html = INDEX.read_text(encoding="utf-8")
    assert html.index('src="ring.js"') < html.index('src="avatar.js"')
    js = (WEB_DIR / "avatar.js").read_text(encoding="utf-8")
    css = (WEB_DIR / "avatar.css").read_text(encoding="utf-8")
    # without WebGL, create() returns null, "gl" is never set, the CSS ring stays
    assert 'if (glRing) app.classList.add("gl");' in js
    assert ".gl #ring-gl { display: block; }" in css


def test_the_page_renders_text_never_html() -> None:
    js = (WEB_DIR / "avatar.js").read_text(encoding="utf-8")
    assert "innerHTML" not in js
    assert "textContent" in js


def test_the_page_knows_every_state_it_animates() -> None:
    css = (WEB_DIR / "avatar.css").read_text(encoding="utf-8")
    for state in ("thinking", "working", "speaking", "listening", "confirm"):
        assert f'[data-state="{state}"]' in css, state


def test_the_page_opens_as_a_ring_and_the_ring_opens_the_panel() -> None:
    html = INDEX.read_text(encoding="utf-8")
    css = (WEB_DIR / "avatar.css").read_text(encoding="utf-8")
    js = (WEB_DIR / "avatar.js").read_text(encoding="utf-8")
    assert 'data-panel="closed"' in html
    assert 'id="ring"' in html
    assert '[data-panel="closed"] #panel { display: none; }' in css
    assert "set_expanded" in js and "move_by" in js
    # a drag never toggles; a click on the ring opens the chat, the ✕ closes it
    assert "if (!wasDrag && onClick) onClick();" in js
    assert "draggable(ring, () => setOpen(true));" in js
    assert (
        'getElementById("close").addEventListener("click", () => setOpen(false))' in js
    )
    # while the chat is open the ring is hidden
    assert '[data-panel="open"] #presence { display: none; }' in css


class FakeWindow:
    def __init__(self):
        self.x, self.y = 100, 200
        self.sizes: list[tuple[int, int]] = []
        self.moves: list[tuple[int, int]] = []

    def resize(self, width, height):
        self.sizes.append((width, height))

    def move(self, x, y):
        self.moves.append((x, y))
        self.x, self.y = x, y


def test_the_window_api_resizes_between_ring_and_panel() -> None:
    api = WindowApi()
    window = FakeWindow()
    api.attach(window)

    assert api.set_expanded(True) is True
    assert api.set_expanded(False) is False
    assert window.sizes == [EXPANDED, COLLAPSED]
    # only a real flag is accepted from the page
    assert api.set_expanded("yes") is False
    assert window.sizes == [EXPANDED, COLLAPSED]


def test_the_window_api_moves_by_small_clamped_steps_only() -> None:
    api = WindowApi()
    window = FakeWindow()
    api.attach(window)

    api.move_by(5, -3)
    api.move_by(10_000, 0)
    api.move_by("5", 1)
    api.move_by(True, 1)
    assert window.moves == [(105, 197), (505, 197)]


def test_the_page_can_reach_only_the_window_methods() -> None:
    public = {name for name in dir(WindowApi) if not name.startswith("_")}
    assert public == {
        "attach",
        "set_expanded",
        "move_by",
        "open_app",
        "quit",
        "wake_status",
        "set_wake",
        "select_area",
        "ui_font",
    }


def test_quit_closes_only_the_orb_window() -> None:
    closed: list = []

    class Window:
        def destroy(self):
            closed.append(True)

    api = WindowApi()
    api.quit()  # no window yet: nothing
    api.attach(Window())
    api.quit()
    assert closed == [True]


def test_open_app_can_only_start_the_app(monkeypatch) -> None:
    from grandpa.frontend.app import launch

    started: list = []
    monkeypatch.setattr(launch, "running_pid", lambda name: None)
    monkeypatch.setattr(
        launch, "launch", lambda name, **_k: started.append(name) or "started"
    )
    assert WindowApi().open_app() == "started"
    assert started == ["app"]


def test_the_window_is_frameless_on_top_and_gets_the_address_after_load() -> None:
    calls: dict = {}

    class Hook:
        def __init__(self):
            self.handlers = []

        def __iadd__(self, handler):
            self.handlers.append(handler)
            return self

    class Window:
        def __init__(self):
            self.events = type("E", (), {"loaded": Hook()})()
            self.js: list[str] = []

        def evaluate_js(self, script):
            self.js.append(script)

    window = Window()

    class FakeWebview:
        @staticmethod
        def create_window(title, url, **kwargs):
            calls["create"] = (title, url, kwargs)
            return window

        @staticmethod
        def start(**kwargs):
            calls["start"] = kwargs
            for handler in window.events.loaded.handlers:
                handler()

    run_window("ws://127.0.0.1:1/avatar?token=t", webview_module=FakeWebview)

    title, url, kwargs = calls["create"]
    assert Path(url) == INDEX
    assert kwargs["frameless"] and kwargs["on_top"]
    assert (kwargs["width"], kwargs["height"]) == COLLAPSED
    assert isinstance(kwargs["js_api"], WindowApi)
    assert calls["start"]["http_server"] is True
    assert window.js == [connect_script("ws://127.0.0.1:1/avatar?token=t")]


def test_the_command_is_registered() -> None:
    from click.testing import CliRunner

    from grandpa.frontend.cli import cli

    result = CliRunner().invoke(cli, ["avatar", "--help"])
    assert result.exit_code == 0, result.output
    assert "--no-window" in result.output


class _QuietSession:
    """Stands in for the orb's real chat session: starting the real one runs
    the chat engine on a background thread that outlives the test and leaves
    the chat printer patched for later tests (test_chat_cmd failed after it)."""

    def __init__(self, **_kwargs) -> None:
        pass

    def warm(self) -> tuple[bool, str]:
        return True, ""

    def stop(self) -> None:
        pass


def test_the_voices_load_only_after_the_server_is_up(monkeypatch) -> None:
    """Loading MMS Tamil (~5 s, holding Python's lock) used to make the
    server miss its start deadline: "The avatar server did not start in time"."""
    from click.testing import CliRunner

    from grandpa.frontend.ui import session_bridge

    monkeypatch.setattr(session_bridge, "SessionBridge", _QuietSession)
    from grandpa.frontend.cli import avatar_cmd
    from grandpa.frontend.ui import avatar_character, avatar_window, lipsync

    order: list[str] = []

    class Server:
        url = "ws://127.0.0.1:1/avatar?token=t"
        character = None

        def start(self, timeout: float = 5.0) -> int:
            order.append(f"server {timeout:.0f}s")
            return 1

        def stop(self) -> None:
            pass

    class Controller:
        speaker = None

        def watch_actions(self) -> None:
            pass

        def unwatch_actions(self) -> None:
            pass

    controller = Controller()
    monkeypatch.setattr(avatar_cmd, "build", lambda **_k: (controller, Server()))
    monkeypatch.setattr(
        lipsync,
        "default_speaker",
        lambda: (order.append("voices") or "SPEAKER", "Voice: on, test."),
    )

    class Report:
        def describe(self) -> str:
            return "Character: test."

    monkeypatch.setattr(avatar_character, "load_character", lambda: (None, Report()))
    monkeypatch.setattr(
        avatar_window, "run_window", lambda *a, **k: order.append("window")
    )
    result = CliRunner().invoke(
        avatar_cmd.avatar, ["--no-mic", "--no-tray", "--no-budget", "--character"]
    )
    assert result.exit_code == 0, result.output
    assert order == ["server 20s", "voices", "window"]
    assert controller.speaker == "SPEAKER"
    assert "Voice: on, test." in result.output


def test_the_orb_is_ring_only_unless_the_character_is_asked_for(monkeypatch) -> None:
    """The 3D character is on hold: by default only the ring is shown."""
    from click.testing import CliRunner

    from grandpa.frontend.ui import session_bridge

    monkeypatch.setattr(session_bridge, "SessionBridge", _QuietSession)
    from grandpa.frontend.cli import avatar_cmd
    from grandpa.frontend.ui import avatar_window, lipsync

    reasons: list[str] = []

    class Server:
        url = "ws://127.0.0.1:1/avatar?token=t"
        character = None

        def start(self, timeout: float = 5.0) -> int:
            return 1

        def stop(self) -> None:
            pass

    class Controller:
        speaker = None

        def ring_only(self, reason: str, *, announce: bool = True) -> bool:
            reasons.append(f"{reason} announce={announce}")
            return True

        def watch_actions(self) -> None:
            pass

        def unwatch_actions(self) -> None:
            pass

    monkeypatch.setattr(avatar_cmd, "build", lambda **_k: (Controller(), Server()))
    monkeypatch.setattr(lipsync, "default_speaker", lambda: (None, "Voice: off."))
    monkeypatch.setattr(avatar_window, "run_window", lambda *a, **k: None)
    result = CliRunner().invoke(
        avatar_cmd.avatar, ["--no-mic", "--no-tray", "--no-budget"]
    )
    assert result.exit_code == 0, result.output
    assert reasons == ["--orb-only announce=False"]  # no "RAM ... MB" note in the chat
    assert "the ring only" in result.output


def test_the_ring_is_one_colour_per_state() -> None:
    # Captain's choice: one colour for each action, never all seven at once.
    ring = (WEB_DIR / "ring.js").read_text(encoding="utf-8")
    assert "uSeven" not in ring and "uniform vec3  uColor;" in ring


def test_the_app_header_orb_follows_the_state_colour() -> None:
    from grandpa.frontend.app.window import WEB_DIR as APP_WEB

    css = (APP_WEB / "app.css").read_text(encoding="utf-8")
    assert "conic-gradient" not in css
    assert '#app[data-state="thinking"] #orb { --glow: var(--yellow);' in css


def test_the_ring_is_grandpa_orb_and_avatar_is_the_3d_feature(monkeypatch) -> None:
    """Captain: "grandpa orb" for the ring; "avatar" is a separate feature."""
    from grandpa.frontend.app.launch import PROGRAMS
    from grandpa.frontend.cli import avatar_cmd, cli

    calls: list[dict] = []
    monkeypatch.setattr(avatar_cmd.avatar, "callback", lambda **kw: calls.append(kw))
    orb = avatar_cmd._orb_command()
    three_d = avatar_cmd._avatar_command()
    assert orb.name == "orb" and "character" not in [p.name for p in orb.params]
    orb.callback(no_window=True)
    three_d.callback(no_window=True)
    assert calls[0]["character"] is False and calls[1]["character"] is True
    assert "orb" in cli.commands and "avatar" in cli.commands
    assert PROGRAMS["avatar"][-1] == "orb"  # the app's "show the orb" opens the ring
