"""The orb's 'select on screen': freeze the screen, drag a box, ask about it.

Like a snipping tool, opened from the orb panel (or by voice): the screen is
captured once, shown full-screen and dimmed in a frameless window on top, and
the user drags a box over the part they mean and types a question (or leaves
it empty to have it described). The box is cut from that capture and the local
vision model (odin-eyes) answers. The capture stays in memory and is dropped;
nothing is saved or sent anywhere.

Refuses on sensitive screens (password managers, Windows Security prompts,
banking), like every other screen feature.
"""

from __future__ import annotations

import base64
import io
import logging
import threading
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_QUESTION = (
    "Describe what is in this part of the screen in two or three short sentences, "
    "and read out any important text in it."
)
TIMEOUT = 300.0  # seconds the overlay waits for a selection

_busy = threading.Lock()


def _capture() -> tuple[Any, str]:
    """(PIL image of the primary screen, active window title)."""
    import mss  # type: ignore[import-not-found]
    from PIL import Image

    title = ""
    try:
        from grandpa.backend.screen_awareness import get_active_window_info

        title = get_active_window_info().window_title or ""
    except Exception:  # noqa: BLE001 - a title is only used for the privacy check
        pass
    with mss.mss() as grab:
        shot = grab.grab(grab.monitors[1])
        image = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    return image, title


def crop_fraction(image: Any, box: dict[str, Any]) -> Any:
    """Cut ``box`` (x, y, w, h as fractions of the screen, 0..1) out of ``image``."""
    width, height = image.size

    def part(key: str) -> float:
        value = box.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(key)
        return min(1.0, max(0.0, float(value)))

    x, y, w, h = part("x"), part("y"), part("w"), part("h")
    left, top = int(x * width), int(y * height)
    right, bottom = int(min(1.0, x + w) * width), int(min(1.0, y + h) * height)
    if right - left < 8 or bottom - top < 8:
        raise ValueError("too small")
    return image.crop((left, top, right, bottom))


def _jpeg(image: Any, *, max_side: int = 1600, quality: int = 85) -> bytes:
    image = image.copy()
    image.thumbnail((max_side, max_side))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=quality)
    return out.getvalue()


class _OverlayApi:
    """What the overlay page may call: hand back a box and a question, or cancel."""

    def __init__(self) -> None:
        self.result: dict[str, Any] | None = None
        self.done_event = threading.Event()
        self.window: Any = None

    def done(self, box: Any = None, question: Any = "") -> None:
        if isinstance(box, dict):
            self.result = {"box": box, "question": str(question or "")[:500]}
        self.done_event.set()
        window = self.window
        if window is not None:
            try:
                window.destroy()
            except Exception:  # noqa: BLE001
                pass


def overlay_html(image_url: str) -> str:
    return _PAGE.replace("__IMAGE__", image_url)


def select_and_ask(webview_module: Any = None) -> dict[str, Any]:
    """Open the overlay, wait for a box, answer about it. Never raises."""
    if not _busy.acquire(blocking=False):
        return {"ok": False, "text": "A selection is already open."}
    try:
        return _select_and_ask(webview_module)
    except Exception as exc:  # noqa: BLE001 - the orb must not crash on this
        logger.exception("screen select failed")
        return {"ok": False, "text": f"Selecting on the screen failed: {exc}"}
    finally:
        _busy.release()


def _select_and_ask(webview_module: Any) -> dict[str, Any]:
    from grandpa.backend.screen.redaction import is_sensitive_screen

    try:
        image, title = _capture()
    except ImportError:
        return {
            "ok": False,
            "text": "Screen capture isn't installed (pip install mss pillow).",
        }
    if is_sensitive_screen(title=title):
        return {
            "ok": False,
            "text": "That window looks private (passwords or payments), so I won't look at it.",
        }
    if webview_module is None:
        import webview as webview_module  # pywebview

    preview = "data:image/jpeg;base64," + base64.b64encode(
        _jpeg(image, max_side=2200, quality=80)
    ).decode("ascii")
    api = _OverlayApi()
    screen = (getattr(webview_module, "screens", None) or [None])[0]
    width = int(getattr(screen, "width", 0) or 1920)
    height = int(getattr(screen, "height", 0) or 1080)
    api.window = webview_module.create_window(
        "Grandpa: select on screen",
        html=overlay_html(preview),
        js_api=api,
        x=0,
        y=0,
        width=width,
        height=height,
        frameless=True,
        easy_drag=False,
        on_top=True,
        background_color="#000000",
    )
    if not api.done_event.wait(TIMEOUT):
        api.done()
        return {"ok": False, "text": "The selection timed out."}
    if api.result is None:
        return {"ok": False, "cancelled": True, "text": ""}
    try:
        part = crop_fraction(image, api.result["box"])
    except ValueError:
        return {"ok": False, "text": "That box was too small. Drag over what you mean."}
    question = api.result["question"].strip() or DEFAULT_QUESTION
    from grandpa.backend.vision.local_model import analyze_image_with_local_model

    answer = analyze_image_with_local_model(
        _jpeg(part), "selection.jpg", "image/jpeg", question
    )
    text = str(answer.get("analysis") or "").strip()
    if not text:
        reason = str(
            answer.get("error") or "the vision model (odin-eyes) did not answer"
        )
        return {"ok": False, "text": f"I couldn't read that part: {reason}"}
    return {"ok": True, "text": text, "question": api.result["question"].strip()}


_PAGE = """<!doctype html>
<html><head><meta charset="utf-8">
<style>
  html, body { margin: 0; height: 100%; overflow: hidden; background: #000; cursor: crosshair;
    font: 14px "Segoe UI", system-ui, sans-serif; user-select: none; }
  #shot { position: fixed; inset: 0; width: 100%; height: 100%; object-fit: fill; }
  #dim { position: fixed; inset: 0; background: rgba(5, 5, 10, .45); }
  #box { position: fixed; display: none; border: 2px solid #D4B06A; border-radius: 6px;
    box-shadow: 0 0 0 9999px rgba(5, 5, 10, .45); }
  #dim.hide { background: transparent; }
  #hint { position: fixed; top: 22px; left: 50%; transform: translateX(-50%); padding: 9px 16px;
    border-radius: 99px; background: rgba(20, 20, 24, .92); color: #f2f2f2; border: 1px solid #3a3a40; }
  #ask { position: fixed; display: none; gap: 6px; padding: 6px; border-radius: 12px;
    background: rgba(20, 20, 24, .96); border: 1px solid #3a3a40; cursor: default; }
  #ask input { width: 300px; padding: 8px 10px; border-radius: 8px; border: 1px solid #44444a;
    background: #0e0e10; color: #f2f2f2; font: inherit; outline: none; }
  #ask input:focus { border-color: #D4B06A; }
  #ask button { padding: 8px 12px; border-radius: 8px; border: 0; font: 600 13px inherit; cursor: pointer; }
  #go { background: #A855F7; color: #fff; } #cancel { background: #2a2a30; color: #ddd; }
</style></head>
<body>
<img id="shot" src="__IMAGE__" alt="">
<div id="dim"></div>
<div id="box"></div>
<div id="hint">Drag over what you want Grandpa to look at. Esc to cancel.</div>
<form id="ask"><input id="q" placeholder="Ask about this, or press Enter to describe it" maxlength="500">
<button type="submit" id="go">Ask</button><button type="button" id="cancel">Cancel</button></form>
<script>
(function () {
  var box = document.getElementById("box"), dim = document.getElementById("dim");
  var ask = document.getElementById("ask"), q = document.getElementById("q");
  var start = null, rect = null;
  function api() { return window.pywebview && window.pywebview.api; }
  function finish(sel) {
    var a = api(); if (!a) return;
    a.done(sel, sel ? q.value : "");
  }
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") finish(null); });
  document.addEventListener("mousedown", function (e) {
    if (e.button !== 0 || ask.contains(e.target)) return;
    start = { x: e.clientX, y: e.clientY }; ask.style.display = "none";
    dim.classList.add("hide"); box.style.display = "block"; draw(e);
  });
  document.addEventListener("mousemove", function (e) { if (start) draw(e); });
  document.addEventListener("mouseup", function (e) {
    if (!start) return; draw(e); start = null;
    if (rect.w < 8 || rect.h < 8) { box.style.display = "none"; dim.classList.remove("hide"); return; }
    var ax = Math.min(rect.x, innerWidth - 470), ay = rect.y + rect.h + 10;
    if (ay > innerHeight - 60) ay = Math.max(10, rect.y - 56);
    ask.style.left = ax + "px"; ask.style.top = ay + "px"; ask.style.display = "flex"; q.focus();
  });
  function draw(e) {
    var x = Math.min(start.x, e.clientX), y = Math.min(start.y, e.clientY);
    rect = { x: x, y: y, w: Math.abs(e.clientX - start.x), h: Math.abs(e.clientY - start.y) };
    box.style.left = x + "px"; box.style.top = y + "px";
    box.style.width = rect.w + "px"; box.style.height = rect.h + "px";
  }
  ask.addEventListener("submit", function (e) {
    e.preventDefault();
    finish({ x: rect.x / innerWidth, y: rect.y / innerHeight, w: rect.w / innerWidth, h: rect.h / innerHeight });
  });
  document.getElementById("cancel").addEventListener("click", function () { finish(null); });
})();
</script></body></html>
"""


__all__ = ["DEFAULT_QUESTION", "crop_fraction", "overlay_html", "select_and_ask"]
