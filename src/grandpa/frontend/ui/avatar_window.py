"""The desktop window for the avatar: a small ring that opens into a chat panel.

pywebview hosts the page in WebView2 on Windows. The page is served by
pywebview's own local file server (``http_server=True``), so its Content
Security Policy can say ``'self'``; the WebSocket address with its per-run token
is handed over with ``evaluate_js`` once the page has loaded, rather than put in
a URL that might be logged.

It opens **collapsed**: a ring-sized window showing only the glowing ring, like
the bubble's orb. A click on the ring opens the panel (the window grows to the
chat size) and another click closes it; a drag moves the window and never
toggles. The page asks for those two things through :class:`WindowApi`, the
only methods exposed to it -- window geometry, nothing that reaches Grandpa.

The window is opaque and dark. WebView2 under pywebview painted a white page
where a transparent one was asked for (seen on Captain's machine), so a solid
background that matches the panel is the reliable look.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)
WEB_DIR = Path(__file__).with_name("avatar_web")
INDEX = WEB_DIR / "index.html"

COLLAPSED = (48, 48)
"""The ring alone."""
EXPANDED = (340, 420)
"""The ring and the chat panel."""

BACKGROUND = "#12141C"

MAX_STEP = 400
"""Largest single drag step accepted from the page, in pixels."""


def missing_pywebview() -> RuntimeError:
    return RuntimeError(
        "The avatar window needs pywebview. Install the avatar extra: "
        'uv sync --extra avatar   (or: pip install -e ".[avatar]"). '
        "Or run `grandpa avatar --no-window` and open the printed address."
    )


def ensure_js_mime() -> None:
    """Serve ``.js`` as JavaScript, whatever the Windows registry says.

    character.js (A3) is an ES module, and a browser refuses a module served as
    ``text/plain`` -- which is what Python's ``mimetypes`` reports for ``.js``
    on Windows machines whose registry maps it that way. Both servers (ours for
    --no-window and pywebview's) ask ``mimetypes``.
    """
    import mimetypes

    mimetypes.add_type("text/javascript", ".js")


def connect_script(ws_url: str) -> str:
    """The one line of JS the window runs: hand the page its address."""
    return f"window.grandpaConnect({json.dumps(ws_url)});"


class WindowApi:
    """What the page may ask of the window: open/close the panel, and move.

    pywebview exposes every public method of this object to the page, so it has
    exactly these: set_expanded and move_by take a flag or plain numbers,
    open_app can only start ``grandpa app``, and quit closes this window.
    """

    def __init__(self, wake: Any = None) -> None:
        self._window: Any = None
        self._lock = threading.Lock()
        self._wake = wake  # private: the page only gets wake_status / set_wake
        self._ring: Any = None  # private: the native ring window, when there is one
        self.expanded = False

    def attach(self, window: Any) -> None:
        self._window = window

    def set_expanded(self, expanded: Any) -> bool:
        if not isinstance(expanded, bool):
            return self.expanded
        with self._lock:
            self.expanded = expanded
            ring = self._ring
            if ring is not None and self._window is not None:
                # Native ring: the panel window only exists while it is open.
                if expanded:
                    self._window.resize(*EXPANDED)
                    key_out_background(self._window, expanded=True)
                    hide_from_taskbar(self._window)
                    ring.place_panel(window_handle(self._window))
                    self._window.show()
                    ring.place_panel(window_handle(self._window))
                    activate(self._window)
                    ring.set_unread(False)
                    ring.hide()
                else:
                    self._window.hide()
                    ring.show()
                return self.expanded
            width, height = EXPANDED if expanded else COLLAPSED
            if self._window is not None:
                self._window.resize(width, height)
                key_out_background(self._window, expanded=expanded)
                keep_on_screen(self._window)
        return self.expanded

    def open_app(self) -> str:
        """Start the desktop app as its own program (never a command from the page)."""
        from grandpa.frontend.app.launch import launch

        try:
            return launch("app")
        except (OSError, ValueError):
            return "failed"

    def wake_status(self) -> dict[str, Any]:
        """Is "Hey Grandpa" listening? For the mic button in the panel."""
        wake = self._wake
        if wake is None:
            return {"available": False, "on": False, "label": "", "error": ""}
        return {
            "available": True,
            "on": bool(wake.enabled and wake.running),
            "label": str(wake.label or ""),
            "error": str(wake.error or ""),
        }

    def set_wake(self, on: Any) -> dict[str, Any]:
        """Turn "Hey Grandpa" listening on or off (and remember it)."""
        if self._wake is not None and isinstance(on, bool):
            self._wake.set_enabled(on)
        return self.wake_status()

    def ui_font(self) -> str:
        """The interface font picked in the app's Settings > Appearance."""
        from grandpa.frontend.app import ui_prefs

        return ui_prefs.load()["font"]

    def select_area(self) -> dict[str, Any]:
        """Freeze the screen, let the user box a part, answer about it.

        See frontend/ui/screen_select.py: the capture stays in memory and
        sensitive windows are refused.
        """
        from grandpa.frontend.ui.screen_select import select_and_ask

        return select_and_ask()

    def quit(self) -> None:
        """Close the orb (its own window only; the app, if open, stays)."""
        window = self._window
        if window is not None:
            window.destroy()

    def move_by(self, dx: Any, dy: Any) -> None:
        if isinstance(dx, bool) or isinstance(dy, bool):
            return
        if not isinstance(dx, (int, float)) or not isinstance(dy, (int, float)):
            return
        dx = max(-MAX_STEP, min(MAX_STEP, int(dx)))
        dy = max(-MAX_STEP, min(MAX_STEP, int(dy)))
        window = self._window
        if window is None or (dx == 0 and dy == 0):
            return
        if self._ring is not None:
            self._ring.nudge(window_handle(window), dx, dy)
            return
        with self._lock:
            window.move(int(window.x) + dx, int(window.y) + dy)


def serve_page() -> tuple[Any, int]:
    """For --no-window: serve the page's folder on loopback. Returns (server, port).

    Only ``avatar_web`` is served, read-only, on ``127.0.0.1``. It holds no
    secret: the token travels in the address the user opens, not in a file.
    """
    import functools
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    class _Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *_args: Any) -> None:  # noqa: D401 - silence
            return

    ensure_js_mime()
    handler = functools.partial(_Quiet, directory=str(WEB_DIR))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(
        target=server.serve_forever, name="grandpa-avatar-page", daemon=True
    ).start()
    return server, server.server_address[1]


def browser_address(ws_url: str, page_port: int) -> str:
    """The page's address for a browser tab, with the socket address in its hash."""
    from urllib.parse import quote

    return f"http://127.0.0.1:{page_port}/index.html#ws={quote(ws_url, safe='')}"


TRAY_OFF = "Tray: off (install the tray extra: uv sync --extra avatar --extra tray)."


class AvatarTray:
    """The tray icon (A6): left-click shows or hides the window; Quit closes it.

    It only shows, hides and closes this one window. It reaches nothing in
    Grandpa, so it cannot become a way around a confirmation.
    """

    def __init__(self, window: Any, pystray_module: Any, image: Any = None) -> None:
        self._window = window
        self._pystray = pystray_module
        self._image = image
        self.visible = True
        self.icon: Any = None
        self._lock = threading.Lock()

    def toggle(self, *_args: Any) -> bool:
        with self._lock:
            if self.visible:
                self._window.hide()
            else:
                self._window.show()
            self.visible = not self.visible
        self._refresh()
        return self.visible

    def quit(self, *_args: Any) -> None:
        self.stop()
        self._window.destroy()

    def label(self, *_args: Any) -> str:
        return "Hide Grandpa" if self.visible else "Show Grandpa"

    def menu(self) -> Any:
        item = self._pystray.MenuItem
        return self._pystray.Menu(
            item(self.label, self.toggle, default=True),
            item("Quit Grandpa", self.quit),
        )

    def start(self) -> None:
        if self._image is None:
            from grandpa.frontend.tray import create_placeholder_icon

            self._image = create_placeholder_icon()
        self.icon = self._pystray.Icon(
            "grandpa-avatar", icon=self._image, title="Grandpa", menu=self.menu()
        )
        run_detached = getattr(self.icon, "run_detached", None)
        if callable(run_detached):
            run_detached()
        else:  # pragma: no cover - older pystray
            threading.Thread(
                target=self.icon.run, name="grandpa-avatar-tray", daemon=True
            ).start()

    def stop(self) -> None:
        icon, self.icon = self.icon, None
        if icon is not None:
            try:
                icon.stop()
            except Exception:  # noqa: BLE001 - the window still closes
                pass

    def _refresh(self) -> None:
        update = getattr(self.icon, "update_menu", None)
        if callable(update):
            try:
                update()
            except Exception:  # noqa: BLE001 - a stale label is harmless
                pass


def start_tray(window: Any, *, pystray_module: Any = None) -> AvatarTray | None:
    """Start the tray icon for ``window``; ``None`` when pystray is missing."""
    if pystray_module is None:
        try:
            import pystray as pystray_module
        except Exception:  # noqa: BLE001 - ImportError, or no display backend
            return None
    tray = AvatarTray(window, pystray_module)
    try:
        tray.start()
    except Exception:  # noqa: BLE001 - no tray is not a broken avatar
        return None
    return tray


def transparent_window() -> bool:
    import os
    import sys

    return sys.platform == "win32" and not os.environ.get("GRANDPA_AVATAR_OPAQUE")


#: The colour Windows makes fully see-through behind the transparent page.
#: Nearly black, so the soft edge of the ring's glow fades into a dark rim
#: rather than a coloured fringe.
KEY_COLOUR = (1, 1, 1)


#: Where the ring's solid line is in the collapsed window. Measured at the
#: old size (opaque from radius 35 to 40 px of a 132 px window, 84 px ring)
#: and scaled with everything else for the 24 px ring (x 24/84) in a 48 px window.
RING_RADIUS = 10.7
RING_HIT_WIDTH = 3.0

#: The ring's resting colour (``--glow`` in avatar_web/avatar.css).
RING_COLOUR = "#E5E7EB"


#: Corner radius of the open chat panel, in 96-dpi pixels.
PANEL_RADIUS = 16


def _dwm_frame(form: Any, *, rounded: bool) -> None:
    """Windows 11's own frame: rounded corners (open panel) or none at all.

    Rounding comes with a thin border; left on for the collapsed ring it drew
    a box around it -- so the ring always gets square corners and no border.
    """
    try:
        import ctypes

        hwnd = int(form.Handle.ToInt64())
        corner = ctypes.c_int(2 if rounded else 1)  # DWMWCP_ROUND / DONOTROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), 4)
        no_border = ctypes.c_uint(0xFFFFFFFE)  # DWMWA_COLOR_NONE
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(no_border), 4)
    except Exception:  # noqa: BLE001 - Windows 10 has neither
        pass


def round_corners(form: Any, radius: float) -> None:
    """Give the open panel round corners.

    Windows 11 rounds the window itself when asked (DWM, smooth edges); the
    window region is the fallback that works everywhere. Runs on the UI thread.
    """
    _dwm_frame(form, rounded=True)
    try:
        from System.Drawing import Rectangle, Region
        from System.Drawing.Drawing2D import GraphicsPath

        size = form.ClientSize
        scale = form.DeviceDpi / 96.0 if getattr(form, "DeviceDpi", 0) else 1.0
        d = int(round(radius * 2 * scale))
        w, h = size.Width, size.Height
        path = GraphicsPath()
        path.AddArc(Rectangle(0, 0, d, d), 180, 90)
        path.AddArc(Rectangle(w - d, 0, d, d), 270, 90)
        path.AddArc(Rectangle(w - d, h - d, d, d), 0, 90)
        path.AddArc(Rectangle(0, h - d, d, d), 90, 90)
        path.CloseFigure()
        form.Region = Region(path)
    except Exception:  # noqa: BLE001 - square corners are only cosmetic
        pass


def activate(window: Any) -> bool:
    """Give our own panel the keyboard, so typing goes straight into it.

    The ring never takes focus (it would steal it from whatever Captain was
    using), so the panel asks for it itself when it opens. It only ever
    activates this window, never another app's.
    """
    try:
        from System import Action

        form = window.native
        form.Invoke(Action(form.Activate))
        return True
    except Exception:  # noqa: BLE001 - focus is a nicety
        return False


def window_handle(window: Any) -> int:
    """The window's HWND (Windows), or 0."""
    try:
        return int(window.native.Handle.ToInt64())
    except Exception:  # noqa: BLE001
        return 0


def hide_from_taskbar(window: Any) -> bool:
    """Keep the orb's window off the taskbar and out of Alt+Tab.

    pywebview makes an ordinary app window, which showed on the taskbar as a
    second "Python" button next to the real app (Captain's screenshot). A
    tool window never gets a taskbar button. Windows only.
    """
    import sys

    if sys.platform != "win32":
        return False
    try:
        import ctypes

        hwnd = int(window.native.Handle.ToInt64())
        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
        wanted = (style | 0x00000080) & ~0x00040000  # +TOOLWINDOW, -APPWINDOW
        if wanted != style:
            user32.SetWindowLongW(hwnd, -20, wanted)
        return True
    except Exception:  # noqa: BLE001 - cosmetic
        return False


class _OrbVisibility:
    """What the tray shows and hides when the ring is its own window."""

    def __init__(self, window: Any, ring: Any, api: WindowApi) -> None:
        self._window = window
        self._ring = ring
        self._api = api

    def hide(self) -> None:
        if self._api.expanded:
            self._api.set_expanded(False)
        self._ring.hide()

    def show(self) -> None:
        self._ring.show()

    def destroy(self) -> None:
        self._window.destroy()


def keep_on_screen(window: Any) -> bool:
    """Pull the window back inside the screen it is on.

    The panel opens from the ring's corner; a ring near the right or bottom
    edge opened it half off the screen (seen on Captain's laptop). Works in
    the form's own pixels, so the display scaling cannot put it wrong.
    Windows only; False when it could not be done.
    """
    import sys

    if sys.platform != "win32":
        return False
    try:
        from System import Action
        from System.Drawing import Point
        from System.Windows.Forms import Screen

        form = window.native

        def apply() -> None:
            area = Screen.FromControl(form).WorkingArea
            x, y = clamp_to_area(
                (form.Left, form.Top, form.Width, form.Height),
                (area.Left, area.Top, area.Width, area.Height),
            )
            if (x, y) != (form.Left, form.Top):
                form.Location = Point(x, y)

        form.Invoke(Action(apply))
        return True
    except Exception:  # noqa: BLE001 - placement only; never break the window
        return False


def clamp_to_area(
    box: tuple[int, int, int, int], area: tuple[int, int, int, int]
) -> tuple[int, int]:
    """Top-left of ``box`` (x, y, width, height) moved the least distance that
    puts it inside ``area`` (x, y, width, height); a box larger than the area
    keeps its top-left corner on screen."""
    x, y, width, height = box
    left, top, area_width, area_height = area
    x = max(left, min(x, left + area_width - width))
    y = max(top, min(y, top + area_height - height))
    return x, y


def key_out_background(window: Any, *, expanded: bool = False) -> bool:
    """Only the ring on screen, and the ring still clickable.

    pywebview gives WebView2 a transparent background but leaves the form's
    own background, which showed as a pale box (seen on Captain's PC). Making
    the form's colour its TransparencyKey removes the box -- but a keyed window
    also lets every click through, the ring included. So under the ring's
    line the form paints a thin band in the ring's own colour: it makes the
    ring clickable and leaves the middle see-through.

    With the panel open the key is switched off: the whole panel must click.
    Windows only; False when it could not be applied.
    """
    import sys

    if sys.platform != "win32" or not transparent_window():
        return False
    try:
        from System import Action  # pythonnet, which pywebview uses on Windows
        from System.Drawing import Bitmap, Color, ColorTranslator, Graphics, SolidBrush
        from System.Drawing.Drawing2D import SmoothingMode

        form = window.native

        def apply() -> None:
            if expanded:
                form.TransparencyKey = Color.Empty
                form.BackgroundImage = None
                form.BackColor = ColorTranslator.FromHtml(BACKGROUND)
                round_corners(form, PANEL_RADIUS)
                return
            form.Region = None  # the collapsed ring is shaped by the key colour
            _dwm_frame(form, rounded=False)  # no corner rounding, no border
            key = Color.FromArgb(*KEY_COLOUR)
            size = form.ClientSize
            # Windows keeps a frameless window at least ~148 px wide, wider
            # than the 88 px asked for; the height is the true scale (DPI).
            short = min(size.Width, size.Height)
            scale = short / COLLAPSED[1] if short else 1.0
            image = Bitmap(max(size.Width, 1), max(size.Height, 1))
            graphics = Graphics.FromImage(image)
            # exact colours only (None is a Python keyword, hence getattr)
            graphics.SmoothingMode = getattr(SmoothingMode, "None")
            graphics.Clear(key)
            # A band of the ring's own colour under the ring's line: the line
            # stays clickable and looks a touch bolder, while the middle stays
            # see-through. (A filled disc made the middle clickable too, but
            # showed as a black dot -- Captain did not want that.)
            outer = (RING_RADIUS + RING_HIT_WIDTH / 2) * scale
            inner = max((RING_RADIUS - RING_HIT_WIDTH / 2) * scale, 0.0)
            band = SolidBrush(ColorTranslator.FromHtml(RING_COLOUR))
            graphics.FillEllipse(
                band,
                float(size.Width / 2 - outer),
                float(size.Height / 2 - outer),
                float(outer * 2),
                float(outer * 2),
            )
            hole = SolidBrush(key)
            graphics.FillEllipse(
                hole,
                float(size.Width / 2 - inner),
                float(size.Height / 2 - inner),
                float(inner * 2),
                float(inner * 2),
            )
            graphics.Dispose()
            form.BackColor = key
            form.BackgroundImage = image
            form.TransparencyKey = key

        form.Invoke(Action(apply))
        return True
    except Exception:  # noqa: BLE001 - cosmetic; never break the window
        return False


def run_window(
    ws_url: str,
    *,
    on_top: bool = True,
    debug: bool = False,
    tray: bool = False,
    echo: Any = None,
    webview_module: Any = None,
    pystray_module: Any = None,
    wake: Any = None,
    server: Any = None,
    ring: Any = None,
) -> None:
    """Open the window and block until it is closed (pywebview owns the loop)."""
    if webview_module is None:
        try:
            import webview as webview_module  # pywebview
        except ImportError as exc:
            raise missing_pywebview() from exc

    ensure_js_mime()
    api = WindowApi(wake)
    ring = (
        start_native_ring(api, server, ring)
        if webview_module_is_real(webview_module)
        else None
    )
    width, height = COLLAPSED
    window = webview_module.create_window(
        "Grandpa",
        str(INDEX),
        js_api=api,
        width=width,
        height=height,
        min_size=COLLAPSED,
        frameless=True,
        easy_drag=False,
        on_top=on_top,
        background_color=BACKGROUND,
        # Only the ring, no box around it. pywebview supports this with
        # WebView2 on Windows; GRANDPA_AVATAR_OPAQUE=1 brings the box back if
        # a machine paints it white.
        transparent=transparent_window(),
        # With the native ring the panel window waits, hidden, until opened.
        hidden=ring is not None,
    )
    api.attach(window)
    if ring is not None:
        api._ring = ring

        def _open() -> None:
            window.evaluate_js("window.grandpaOpen && window.grandpaOpen()")

        ring.on_click = lambda: threading.Thread(target=_open, daemon=True).start()

        def _toggle() -> None:
            if api.expanded:
                window.evaluate_js("window.grandpaClose && window.grandpaClose()")
            else:
                _open()

        ring.on_hotkey = lambda: threading.Thread(target=_toggle, daemon=True).start()

        # Ctrl+Alt+A (the Start-menu shortcut) asks a running orb to close.
        def _quit() -> None:
            ring.hide()  # gone at once; the rest of the shutdown follows
            window.hide()
            api.quit()

        ring.on_quit = lambda: threading.Thread(target=_quit, daemon=True).start()

    def _hand_over(*_args: Any) -> None:
        window.evaluate_js(connect_script(ws_url))

    window.events.loaded += _hand_over
    if hasattr(window.events, "shown"):
        window.events.shown += lambda *_a: key_out_background(window)
        window.events.shown += lambda *_a: hide_from_taskbar(window)
    if ring is not None:
        # pywebview shows the window once while starting even when hidden;
        # with the native ring the closed panel must stay out of sight (it
        # drew a second, big ring on Captain's screen).
        def _stay_hidden(*_a: Any) -> None:
            if not api.expanded:
                window.hide()

        if hasattr(window.events, "shown"):
            window.events.shown += _stay_hidden
        window.events.loaded += _stay_hidden
    icon = None
    if tray:
        target = window if ring is None else _OrbVisibility(window, ring, api)
        icon = start_tray(target, pystray_module=pystray_module)
        if echo is not None:
            echo(
                "Tray: click the Grandpa icon to show or hide him."
                if icon
                else TRAY_OFF
            )
    try:
        webview_module.start(http_server=True, debug=debug)
    finally:
        if icon is not None:
            icon.stop()
        if ring is not None:
            ring.close()


def webview_module_is_real(webview_module: Any) -> bool:
    """Tests pass a fake pywebview; the native ring is only for the real one."""
    return getattr(webview_module, "__name__", "") == "webview"


def native_ring_wanted() -> bool:
    import os
    import sys

    return sys.platform == "win32" and os.environ.get("GRANDPA_ORB_WEB_RING", "") != "1"


def early_ring() -> Any:
    """Put the ring on screen first, busy-breathing while the orb loads.

    Voice, wake word and the window take several seconds to start; drawing
    the ring first means the key press shows something within a second or
    two. :func:`run_window` takes it over when everything is ready.
    """
    if not native_ring_wanted():
        return None
    try:
        from grandpa.frontend.ui.ring_native import RingWindow

        ring = RingWindow()
        ring.set_state("thinking")
        return ring if ring.start() else None
    except Exception:  # noqa: BLE001 - the window brings its own ring later
        logger.debug("early ring unavailable", exc_info=True)
        return None


def start_native_ring(api: WindowApi, server: Any = None, ring: Any = None) -> Any:
    """The smooth native ring (Windows), following the server's state.

    *ring* is one already on screen (:func:`early_ring`). ``None`` when it
    cannot run (not Windows, ``GRANDPA_ORB_WEB_RING=1``, or the window
    failed): the page's own ring is used instead.
    """
    if not native_ring_wanted():
        return None
    try:
        from grandpa.frontend.ui.avatar_states import ChatMessage, StateMessage
        from grandpa.frontend.ui.ring_native import RingWindow

        reused = ring is not None
        ring = ring or RingWindow()
        if server is not None and getattr(server, "on_talk", None) is not None:
            talk = server.on_talk
            ring.on_right_click = lambda: threading.Thread(
                target=talk, daemon=True
            ).start()
        if not reused and not ring.start():
            return None
        ring.set_state("idle")  # loaded: resting until something happens
        if server is not None:

            def follow(message: Any) -> None:
                if isinstance(message, StateMessage):
                    ring.set_state(str(message.state))
                elif isinstance(message, ChatMessage):
                    if message.role == "grandpa" and not api.expanded:
                        ring.set_unread(True)

            server.on_broadcast = follow
        return ring
    except Exception:  # noqa: BLE001 - the page's ring still works
        logger.warning("native ring unavailable", exc_info=True)
        return None


__all__ = [
    "AvatarTray",
    "BACKGROUND",
    "COLLAPSED",
    "EXPANDED",
    "INDEX",
    "WEB_DIR",
    "WindowApi",
    "browser_address",
    "connect_script",
    "ensure_js_mime",
    "missing_pywebview",
    "run_window",
    "serve_page",
    "start_tray",
    "TRAY_OFF",
]
