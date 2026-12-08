"""The orb's ring as its own small native window: smooth, breathing, no taskbar.

Why not the web page: the page's window can only cut its background out with
a colour key, which is all-or-nothing per pixel. That gave the ring jagged
edges, a centre that let clicks through (or a black disc when filled), and a
"Python" button on the taskbar.

This window is a Windows *layered* window drawn with per-pixel alpha:

* edges are anti-aliased (drawn 4x larger, then scaled down);
* the centre is filled at alpha 1/255 -- invisible, but it takes the click;
* it is a tool window, so it never shows on the taskbar or in Alt+Tab;
* it breathes in every state, faster when Grandpa is busy, in the state's
  colour (the same palette as the panel).

The chat panel is still the web page; clicking the ring opens it.
:func:`render_frame` is plain Pillow so it is tested on any OS; the window
itself is Windows only, and :class:`RingWindow.start` returns False elsewhere
so the caller keeps the old in-page ring.
"""

from __future__ import annotations

import functools
import json
import logging
import math
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable

from grandpa.frontend.ui import palette

logger = logging.getLogger(__name__)

#: Window and ring size in 96-dpi pixels (the panel's old collapsed ring).
WINDOW = 48
RING = 26
LINE = 2.5
SUPERSAMPLE = 4
FPS_BUSY = 30
FPS_RESTING = 20


@dataclass(frozen=True)
class Motion:
    period: float  # seconds per breath
    low: float  # smallest scale
    high: float  # largest scale
    dim: float  # opacity at the smallest point (1.0 = never dims)
    dashed: bool = False


#: How each state breathes. Resting slow and gentle; busy states quicker.
MOTION: dict[str, Motion] = {
    "idle": Motion(3.6, 0.84, 1.06, 0.55),
    "done": Motion(2.6, 0.86, 1.08, 0.65),
    "error": Motion(1.2, 0.86, 1.08, 0.60),
    "thinking": Motion(1.0, 0.86, 1.08, 0.70),
    "listening": Motion(0.75, 0.84, 1.10, 0.70),
    "speaking": Motion(0.45, 0.88, 1.08, 0.80),
    "confirm": Motion(1.4, 0.86, 1.08, 0.65),
    "working": Motion(1.1, 0.90, 1.06, 0.85, dashed=True),
}
RESTING = {"idle", "done", "error"}


def state_colour(state: str) -> str:
    """The orb's colour for an avatar state (the panel uses the same)."""
    from grandpa.frontend.ui.avatar_states import STATE_COLOURS, AvatarState

    try:
        return STATE_COLOURS[AvatarState(state)]
    except ValueError:
        return palette.NEUTRAL_WHITE


def breath(state: str, t: float) -> tuple[float, float]:
    """(scale, opacity) of the ring at time *t* seconds."""
    motion = MOTION.get(state, MOTION["idle"])
    wave = 0.5 - 0.5 * math.cos(2 * math.pi * (t % motion.period) / motion.period)
    scale = motion.low + (motion.high - motion.low) * wave
    opacity = motion.dim + (1.0 - motion.dim) * wave
    return scale, opacity


def render_frame(
    size: int,
    state: str = "idle",
    t: float = 0.0,
    *,
    unread: bool = False,
    colour: str | None = None,
) -> Any:
    """One frame of the ring as a ``size`` x ``size`` RGBA Pillow image."""
    from PIL import Image, ImageDraw, ImageFilter

    ss = SUPERSAMPLE
    big = size * ss
    unit = big / WINDOW  # one 96-dpi pixel in the big image
    red, green, blue = palette.rgb(colour or state_colour(state))
    scale, opacity = breath(state, t)
    centre = big / 2
    radius = (RING / 2 - LINE / 2) * scale * unit
    width = max(1, round(LINE * unit))

    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    box = (centre - radius, centre - radius, centre + radius, centre + radius)
    alpha = round(255 * opacity)
    motion = MOTION.get(state, MOTION["idle"])
    # A thin dark edge under the line: a white ring on a white window or
    # wallpaper was invisible. The edge makes it show on light and dark alike.
    edge = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    edge_draw = ImageDraw.Draw(edge)
    edge_width = width + max(2, round(1.2 * unit))
    pad = (edge_width - width) / 2
    edge_box = (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)
    shade = (0, 0, 0, round(150 * opacity))
    paint = (red, green, blue, alpha)
    if motion.dashed:
        turn = (t % 2.0) / 2.0 * 360
        for k in range(8):
            start = turn + k * 45
            edge_draw.arc(edge_box, start, start + 28, fill=shade, width=edge_width)
            draw.arc(box, start, start + 28, fill=paint, width=width)
    else:
        edge_draw.ellipse(edge_box, outline=shade, width=edge_width)
        draw.ellipse(box, outline=paint, width=width)

    # Soft glow: the ring blurred, under the ring.
    glow = layer.filter(ImageFilter.GaussianBlur(radius=2.5 * unit))
    glow_alpha = glow.getchannel("A").point(lambda v: int(v * 0.6))
    glow.putalpha(glow_alpha)
    frame = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    # Alpha 1 inside the ring: invisible, but Windows sends it the click.
    inner = radius + width / 2
    ImageDraw.Draw(frame).ellipse(
        (centre - inner, centre - inner, centre + inner, centre + inner),
        fill=(red, green, blue, 1),
    )
    frame = Image.alpha_composite(frame, glow)
    frame = Image.alpha_composite(frame, edge)
    frame = Image.alpha_composite(frame, layer)
    if unread:
        dot = 3 * unit
        cx, cy = centre + radius * 0.75, centre - radius * 0.75
        amber = palette.rgb(palette.AMBER_UNREAD)
        ImageDraw.Draw(frame).ellipse(
            (cx - dot, cy - dot, cx + dot, cy + dot), fill=(*amber, 255)
        )
    return frame.resize((size, size), Image.LANCZOS)


def premultiplied_bgra(image: Any) -> bytes:
    """Pixels as Windows wants them for UpdateLayeredWindow."""
    red, green, blue, alpha = image.split()
    from PIL import ImageChops

    red = ImageChops.multiply(red, alpha)
    green = ImageChops.multiply(green, alpha)
    blue = ImageChops.multiply(blue, alpha)
    from PIL import Image

    return Image.merge("RGBA", (blue, green, red, alpha)).tobytes()


# --- where the ring sits -------------------------------------------------------


def _position_file():
    from grandpa.core.runtime_paths import grandpa_home

    return grandpa_home() / "orb-position.json"


def load_position() -> tuple[int, int] | None:
    try:
        data = json.loads(_position_file().read_text(encoding="utf-8"))
        return int(data["x"]), int(data["y"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_position(x: int, y: int) -> None:
    try:
        path = _position_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"x": int(x), "y": int(y)}), encoding="utf-8")
    except OSError:
        logger.debug("orb position not saved", exc_info=True)


# --- the window (Windows) ------------------------------------------------------


@functools.lru_cache(maxsize=1)
def _win32() -> tuple[Any, Any, Any]:  # pragma: no cover - Windows only
    """user32, gdi32, kernel32 with 64-bit-safe signatures for what we call."""
    import ctypes
    import ctypes.wintypes as wt

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    sigs = [
        (kernel32.GetModuleHandleW, [wt.LPCWSTR], wt.HMODULE),
        (user32.LoadCursorW, [wt.HINSTANCE, ctypes.c_void_p], wt.HANDLE),
        (
            user32.CreateWindowExW,
            [
                wt.DWORD,
                wt.LPCWSTR,
                wt.LPCWSTR,
                wt.DWORD,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                wt.HWND,
                wt.HMENU,
                wt.HINSTANCE,
                wt.LPVOID,
            ],
            wt.HWND,
        ),
        (user32.RegisterClassExW, [ctypes.c_void_p], wt.WORD),
        (
            user32.DefWindowProcW,
            [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM],
            ctypes.c_ssize_t,
        ),
        (user32.ShowWindow, [wt.HWND, ctypes.c_int], wt.BOOL),
        (
            user32.SetTimer,
            [wt.HWND, ctypes.c_size_t, wt.UINT, ctypes.c_void_p],
            ctypes.c_size_t,
        ),
        (user32.KillTimer, [wt.HWND, ctypes.c_size_t], wt.BOOL),
        (user32.PostMessageW, [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM], wt.BOOL),
        (
            user32.SendMessageW,
            [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM],
            ctypes.c_ssize_t,
        ),
        (user32.MonitorFromWindow, [wt.HWND, wt.DWORD], wt.HANDLE),
        (user32.GetMonitorInfoW, [wt.HANDLE, ctypes.c_void_p], wt.BOOL),
        (user32.GetWindowRect, [wt.HWND, ctypes.POINTER(wt.RECT)], wt.BOOL),
        (
            user32.SetWindowPos,
            [
                wt.HWND,
                wt.HWND,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                wt.UINT,
            ],
            wt.BOOL,
        ),
        (user32.SetCapture, [wt.HWND], wt.HWND),
        (user32.DestroyWindow, [wt.HWND], wt.BOOL),
        (user32.GetDC, [wt.HWND], wt.HDC),
        (user32.ReleaseDC, [wt.HWND, wt.HDC], ctypes.c_int),
        (
            user32.UpdateLayeredWindow,
            [
                wt.HWND,
                wt.HDC,
                ctypes.c_void_p,
                ctypes.c_void_p,
                wt.HDC,
                ctypes.c_void_p,
                wt.DWORD,
                ctypes.c_void_p,
                wt.DWORD,
            ],
            wt.BOOL,
        ),
        (gdi32.CreateCompatibleDC, [wt.HDC], wt.HDC),
        (
            gdi32.CreateDIBSection,
            [
                wt.HDC,
                ctypes.c_void_p,
                wt.UINT,
                ctypes.POINTER(ctypes.c_void_p),
                wt.HANDLE,
                wt.DWORD,
            ],
            wt.HBITMAP,
        ),
        (gdi32.SelectObject, [wt.HDC, wt.HGDIOBJ], wt.HGDIOBJ),
        (gdi32.DeleteObject, [wt.HGDIOBJ], wt.BOOL),
        (gdi32.DeleteDC, [wt.HDC], wt.BOOL),
    ]
    for function, args, result in sigs:
        function.argtypes = args
        function.restype = result
    return user32, gdi32, kernel32


WM_APP_UPDATE = 0x8001
WM_APP_SHOW = 0x8002
WM_APP_HIDE = 0x8003
WM_APP_PLACE = 0x8004
WM_APP_NUDGE = 0x8005
HOTKEY_ID = 0x6701
HOTKEY_MODIFIERS = 0x0001 | 0x0002 | 0x4000  # MOD_ALT | MOD_CONTROL | MOD_NOREPEAT
HOTKEY_KEY = 0x51  # Q
HOTKEY_LABEL = "Ctrl+Alt+Q"
#: Both keys sit under the left hand. (Ctrl+Alt+Space was taken by another
#: program on Captain's laptop, so the panel key never reached the orb.)
#: Ctrl+Alt+A turns the whole orb on and off. It belongs to the Start-menu
#: shortcut (which works even when the orb is not running), not to the orb.
TOGGLE_KEY_LABEL = "Ctrl+Alt+A"
CLASS_NAME = "GrandpaOrbRing"
QUIT_MESSAGE = "Grandpa.Orb.Quit"
# The ring window's title while its orb shuts down, so a second press of the
# key knows to wait for it instead of asking it to quit again.
CLOSING_TITLE = "Grandpa (closing)"


def orb_window_state() -> str:
    """'none', 'running' or 'closing': what the ring window of a running orb says.

    Windows only; elsewhere always 'none'.
    """
    import sys

    if sys.platform != "win32":
        return "none"
    import ctypes

    user32 = ctypes.windll.user32
    user32.FindWindowW.restype = ctypes.c_void_p
    hwnd = user32.FindWindowW(CLASS_NAME, None)
    if not hwnd:
        return "none"
    buffer = ctypes.create_unicode_buffer(64)
    user32.GetWindowTextW(ctypes.c_void_p(hwnd), buffer, 64)
    return "closing" if buffer.value == CLOSING_TITLE else "running"


def ask_running_orb_to_quit() -> bool:
    """Tell a running orb (its ring window) to close itself. Windows only.

    Returns False when no ring window is open. The orb closes cleanly: the
    message only asks; the orb's own quit path does the rest.
    """
    import sys

    if sys.platform != "win32":
        return False
    import ctypes

    user32 = ctypes.windll.user32
    user32.FindWindowW.restype = ctypes.c_void_p
    hwnd = user32.FindWindowW(CLASS_NAME, None)
    if not hwnd:
        return False
    message = user32.RegisterWindowMessageW(QUIT_MESSAGE)
    user32.PostMessageW(ctypes.c_void_p(hwnd), message, 0, 0)
    return True


def panel_origin(
    ring: tuple[int, int, int, int],
    panel: tuple[int, int],
    area: tuple[int, int, int, int],
) -> tuple[int, int]:
    """Top-left for the panel so it opens from the ring toward the screen.

    ``ring`` is (left, top, right, bottom), ``panel`` (width, height) and
    ``area`` the work area (left, top, right, bottom), all in real pixels. A
    ring on the right half opens the panel to its left; on the bottom half,
    upward. The result is kept inside the work area.
    """
    left, top, right, bottom = ring
    width, height = panel
    a_left, a_top, a_right, a_bottom = area
    centre_x, centre_y = (a_left + a_right) / 2, (a_top + a_bottom) / 2
    x = right - width if (left + right) / 2 > centre_x else left
    y = bottom - height if (top + bottom) / 2 > centre_y else top
    x = max(a_left, min(x, a_right - width))
    y = max(a_top, min(y, a_bottom - height))
    return int(x), int(y)


class RingWindow:
    """A breathing ring in its own layered window. Windows only.

    ``on_click`` runs for a click that did not drag; ``on_right_click`` for a
    right-click. Both are called on the ring's own thread and must return
    quickly (hand work to another thread).
    """

    def __init__(
        self,
        on_click: Callable[[], None] | None = None,
        on_right_click: Callable[[], None] | None = None,
        on_hotkey: Callable[[], None] | None = None,
        on_quit: Callable[[], None] | None = None,
    ) -> None:
        self.on_quit = on_quit
        self._quit_message = 0
        self.on_click = on_click
        self.on_right_click = on_right_click
        self.on_hotkey = on_hotkey
        self.hotkey_ok = False
        self.state = "idle"
        self.unread = False
        self.visible = True
        self.hwnd: int = 0
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None
        self._started = time.monotonic()
        self._size = WINDOW
        self._keep: list[Any] = []  # ctypes callbacks must outlive the window

    # -- public, any thread --------------------------------------------------

    def start(self, timeout: float = 5.0) -> bool:
        import sys

        if sys.platform != "win32":
            return False
        self._thread = threading.Thread(
            target=self._run, name="grandpa-ring", daemon=True
        )
        self._thread.start()
        self._ready.wait(timeout)
        return bool(self.hwnd)

    def set_state(self, state: str) -> None:
        self.state = state if state in MOTION else "idle"

    def set_unread(self, unread: bool) -> None:
        self.unread = bool(unread)

    def show(self) -> None:
        self.visible = True
        self._post(WM_APP_SHOW)

    def hide(self) -> None:
        self.visible = False
        self._post(WM_APP_HIDE)

    def place_panel(self, panel_hwnd: int) -> None:
        """Move the panel window next to the ring (on the ring's thread, which
        works in real pixels whatever the display scaling)."""
        if self.hwnd and panel_hwnd:
            _win32()[0].SendMessageW(self.hwnd, WM_APP_PLACE, panel_hwnd, 0)

    def nudge(self, panel_hwnd: int, dx: float, dy: float) -> None:
        """Move the panel by (dx, dy) page pixels from where it really is.

        pywebview's own ``move`` starts from a remembered position that goes
        stale once the panel has been placed natively, which made the panel
        jump across the screen when dragged.
        """
        if self.hwnd and panel_hwnd:
            self._nudge_by = (float(dx), float(dy))
            _win32()[0].SendMessageW(self.hwnd, WM_APP_NUDGE, panel_hwnd, 0)

    def position(self) -> tuple[int, int, int]:
        """(x, y, size) of the window in screen pixels."""
        if not self.hwnd:
            return 0, 0, self._size
        import ctypes
        import ctypes.wintypes as wt

        rect = wt.RECT()
        _win32()[0].GetWindowRect(self.hwnd, ctypes.byref(rect))
        return rect.left, rect.top, self._size

    def close(self) -> None:
        self._post(0x0010)  # WM_CLOSE
        if self._thread is not None:
            self._thread.join(timeout=2)

    def _post(self, message: int) -> None:
        if self.hwnd:
            _win32()[0].PostMessageW(self.hwnd, message, 0, 0)

    # -- the window's own thread -----------------------------------------------

    def _run(self) -> None:  # pragma: no cover - needs a Windows desktop
        try:
            self._create()
        except Exception:  # noqa: BLE001 - no ring window: the caller falls back
            logger.warning("native orb ring failed to start", exc_info=True)
            self.hwnd = 0
            self._ready.set()
            return
        self._ready.set()
        self._loop()

    def _create(self) -> None:  # pragma: no cover - needs a Windows desktop
        import ctypes
        import ctypes.wintypes as wt

        user32, _gdi32, kernel32 = _win32()
        self._user32 = user32
        try:
            # Sharp at any display scale: this thread's windows get real pixels
            # (DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2), not a blurred bitmap.
            ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
        except (AttributeError, OSError):
            pass
        proc_type = ctypes.WINFUNCTYPE(
            ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM
        )
        proc = proc_type(self._wndproc)
        self._keep.append(proc)

        class WNDCLASSEXW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wt.UINT),
                ("style", wt.UINT),
                ("lpfnWndProc", proc_type),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE),
                ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE),
                ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR),
                ("lpszClassName", wt.LPCWSTR),
                ("hIconSm", wt.HICON),
            ]

        instance = kernel32.GetModuleHandleW(None)
        name = CLASS_NAME
        self._quit_message = ctypes.windll.user32.RegisterWindowMessageW(QUIT_MESSAGE)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = proc
        wc.hInstance = instance
        wc.hCursor = user32.LoadCursorW(None, ctypes.c_void_p(32649))  # IDC_HAND
        wc.lpszClassName = name
        if not user32.RegisterClassExW(ctypes.byref(wc)):
            if ctypes.get_last_error() not in (0, 1410):  # 1410: already registered
                raise OSError("RegisterClassExW failed")

        try:
            dpi = ctypes.windll.user32.GetDpiForSystem() or 96
        except AttributeError:
            dpi = 96
        self._size = max(24, round(WINDOW * dpi / 96))
        x, y = self._start_position()
        ex_style = 0x00080000 | 0x00000080 | 0x00000008 | 0x08000000
        # WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_TOPMOST | WS_EX_NOACTIVATE
        hwnd = user32.CreateWindowExW(
            ex_style,
            name,
            "Grandpa",
            0x80000000,
            x,
            y,
            self._size,
            self._size,
            None,
            None,
            instance,
            None,
        )  # WS_POPUP
        if not hwnd:
            raise OSError("CreateWindowExW failed")
        self.hwnd = hwnd
        self._paint()
        user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
        user32.SetTimer(hwnd, 1, int(1000 / FPS_BUSY), None)
        # Ctrl+Alt+Q opens or closes the chat panel from anywhere. If another
        # app already owns it, the orb still works by clicking.
        self.hotkey_ok = bool(
            ctypes.windll.user32.RegisterHotKey(
                wt.HWND(hwnd), HOTKEY_ID, HOTKEY_MODIFIERS, HOTKEY_KEY
            )
        )

    def _start_position(self) -> tuple[int, int]:  # pragma: no cover - Windows
        import ctypes
        import ctypes.wintypes as wt

        area = wt.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)
        saved = load_position()
        if saved is not None:
            x, y = saved
            if (
                area.left <= x <= area.right - self._size
                and area.top <= y <= area.bottom - self._size
            ):
                return x, y
        margin = self._size // 2
        return area.right - self._size - margin, area.bottom - self._size * 3

    def _loop(self) -> None:  # pragma: no cover - needs a Windows desktop
        import ctypes
        import ctypes.wintypes as wt

        msg = wt.MSG()
        user32 = ctypes.windll.user32
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _closing(self, hwnd: Any) -> None:  # pragma: no cover - needs Windows
        """Quit once: mark the window as closing, then run the orb's quit path."""
        import ctypes

        if getattr(self, "_quitting", False):
            return
        self._quitting = True
        ctypes.windll.user32.SetWindowTextW(ctypes.c_void_p(hwnd), CLOSING_TITLE)
        if self.on_quit:
            self.on_quit()

    def _paint(self) -> None:  # pragma: no cover - needs a Windows desktop
        import ctypes
        import ctypes.wintypes as wt

        user32, gdi32, _kernel32 = _win32()
        size = self._size
        frame = render_frame(
            size, self.state, time.monotonic() - self._started, unread=self.unread
        )
        pixels = premultiplied_bgra(frame)

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wt.DWORD),
                ("biWidth", wt.LONG),
                ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD),
            ]

        class BLENDFUNCTION(ctypes.Structure):
            _fields_ = [
                ("BlendOp", ctypes.c_ubyte),
                ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte),
                ("AlphaFormat", ctypes.c_ubyte),
            ]

        header = BITMAPINFOHEADER(
            ctypes.sizeof(BITMAPINFOHEADER), size, -size, 1, 32, 0, 0, 0, 0, 0, 0
        )
        screen = user32.GetDC(None)
        memory = gdi32.CreateCompatibleDC(screen)
        bits = ctypes.c_void_p()
        bitmap = gdi32.CreateDIBSection(
            memory, ctypes.byref(header), 0, ctypes.byref(bits), None, 0
        )
        old = gdi32.SelectObject(memory, bitmap)
        ctypes.memmove(bits, pixels, len(pixels))
        point_src = wt.POINT(0, 0)
        dims = wt.SIZE(size, size)
        blend = BLENDFUNCTION(0, 0, 255, 1)  # AC_SRC_OVER, AC_SRC_ALPHA
        user32.UpdateLayeredWindow(
            self.hwnd,
            screen,
            None,
            ctypes.byref(dims),
            memory,
            ctypes.byref(point_src),
            0,
            ctypes.byref(blend),
            2,  # ULW_ALPHA
        )
        gdi32.SelectObject(memory, old)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory)
        user32.ReleaseDC(None, screen)

    def _place(self, panel: int) -> None:  # pragma: no cover - Windows only
        import ctypes
        import ctypes.wintypes as wt

        class MONITORINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wt.DWORD),
                ("rcMonitor", wt.RECT),
                ("rcWork", wt.RECT),
                ("dwFlags", wt.DWORD),
            ]

        user32 = _win32()[0]
        ring, box = wt.RECT(), wt.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(ring))
        user32.GetWindowRect(panel, ctypes.byref(box))
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        monitor = user32.MonitorFromWindow(self.hwnd, 2)  # MONITOR_DEFAULTTONEAREST
        user32.GetMonitorInfoW(monitor, ctypes.byref(info))
        work = info.rcWork
        x, y = panel_origin(
            (ring.left, ring.top, ring.right, ring.bottom),
            (box.right - box.left, box.bottom - box.top),
            (work.left, work.top, work.right, work.bottom),
        )
        user32.SetWindowPos(panel, None, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010)

    def _wndproc(self, hwnd, message, wparam, lparam):  # pragma: no cover - Windows
        import ctypes
        import ctypes.wintypes as wt

        user32 = self._user32 if hasattr(self, "_user32") else _win32()[0]
        try:
            if message == 0x0113:  # WM_TIMER
                if self.visible:
                    resting = self.state in RESTING and not self.unread
                    now = time.monotonic()
                    gap = 1 / (FPS_RESTING if resting else FPS_BUSY)
                    if now - getattr(self, "_last", 0.0) >= gap * 0.9:
                        self._last = now
                        self._paint()
                return 0
            if message == WM_APP_SHOW:
                self._paint()
                user32.ShowWindow(hwnd, 4)
                return 0
            if message == 0x0112 and (wparam & 0xFFF0) == 0xF150:
                # WM_SYSCOMMAND / SC_HOTKEY: the Start-menu key pressed again.
                # Windows gives the key to the process the shortcut started
                # (this orb) instead of running the shortcut a second time,
                # so here it means "turn off".
                self._closing(hwnd)
                return 0
            if self._quit_message and message == self._quit_message:
                self._closing(hwnd)
                return 0
            if message == 0x0312:  # WM_HOTKEY
                if wparam == HOTKEY_ID and self.on_hotkey:
                    self.on_hotkey()
                return 0
            if message == WM_APP_NUDGE:
                dx, dy = getattr(self, "_nudge_by", (0.0, 0.0))
                try:
                    import ctypes as _c

                    dpi = _c.windll.user32.GetDpiForWindow(wparam) or 96
                except (AttributeError, OSError):
                    dpi = 96
                rect = wt.RECT()
                user32.GetWindowRect(wparam, ctypes.byref(rect))
                scale = dpi / 96
                user32.SetWindowPos(
                    wparam,
                    None,
                    rect.left + round(dx * scale),
                    rect.top + round(dy * scale),
                    0,
                    0,
                    0x0001 | 0x0004 | 0x0010,
                )
                return 0
            if message == WM_APP_PLACE:
                self._place(wparam)
                return 0
            if message == WM_APP_HIDE:
                user32.ShowWindow(hwnd, 0)
                return 0
            if message == 0x0201:  # WM_LBUTTONDOWN
                point = wt.POINT()
                user32.GetCursorPos(ctypes.byref(point))
                x, y, _ = self.position()
                self._press = (point.x, point.y, x, y, False)
                user32.SetCapture(hwnd)
                return 0
            if message == 0x0200 and getattr(self, "_press", None):  # WM_MOUSEMOVE
                px, py, wx, wy, dragging = self._press
                point = wt.POINT()
                user32.GetCursorPos(ctypes.byref(point))
                dx, dy = point.x - px, point.y - py
                if dragging or abs(dx) + abs(dy) > 4:
                    self._press = (px, py, wx, wy, True)
                    user32.SetWindowPos(
                        hwnd, None, wx + dx, wy + dy, 0, 0, 0x0001 | 0x0004 | 0x0010
                    )
                return 0
            if message == 0x0202:  # WM_LBUTTONUP
                press, self._press = getattr(self, "_press", None), None
                user32.ReleaseCapture()
                if press and press[4]:
                    x, y, _ = self.position()
                    save_position(x, y)
                elif press and self.on_click:
                    self.unread = False
                    self.on_click()
                return 0
            if message == 0x0205:  # WM_RBUTTONUP
                if self.on_right_click:
                    self.on_right_click()
                return 0
            if message == 0x0010:  # WM_CLOSE
                user32.KillTimer(hwnd, 1)
                ctypes.windll.user32.UnregisterHotKey(wt.HWND(hwnd), HOTKEY_ID)
                user32.DestroyWindow(hwnd)
                return 0
            if message == 0x0002:  # WM_DESTROY
                self.hwnd = 0
                user32.PostQuitMessage(0)
                return 0
        except Exception:  # noqa: BLE001 - never let a paint error kill the loop
            logger.debug("orb ring message failed", exc_info=True)
            return 0
        return user32.DefWindowProcW(hwnd, message, wparam, lparam)


__all__ = [
    "ask_running_orb_to_quit",
    "MOTION",
    "RingWindow",
    "breath",
    "panel_origin",
    "load_position",
    "premultiplied_bgra",
    "render_frame",
    "save_position",
]
