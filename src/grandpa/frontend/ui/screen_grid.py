"""The screen grid overlay: numbered boxes over the screen, steered by voice.

A see-through, always-on-top window that never takes focus and lets the mouse
through. It only draws: the grid's state (which box, open or closed) lives in
``backend/desktop/control/grid.py``'s file, which the orb's commands change;
this window reads it a few times a second and redraws, and closes itself when
the grid is closed or has been idle (two minutes).

Run as its own process: ``grandpa grid`` (``python -m
grandpa.frontend.ui.screen_grid``), started by "show grid".
"""

from __future__ import annotations

import logging
import sys

from grandpa.backend.desktop.control import grid

logger = logging.getLogger(__name__)

KEY = "#010203"  # drawn in this colour = see-through (Windows transparent key)
LINE = "#E0B341"  # Grandpa gold
BADGE = "#1B1D26"
TEXT = "#FFFFFF"
POLL_MS = 120


def _no_focus_click_through(hwnd: int) -> None:
    """The overlay never takes focus and lets every click reach the app below."""
    if sys.platform != "win32":
        return
    import ctypes

    user32 = ctypes.windll.user32
    gwl_exstyle = -20
    ws_ex_layered, ws_ex_transparent = 0x00080000, 0x00000020
    ws_ex_noactivate, ws_ex_toolwindow = 0x08000000, 0x00000080
    style = user32.GetWindowLongW(hwnd, gwl_exstyle)
    user32.SetWindowLongW(
        hwnd,
        gwl_exstyle,
        style | ws_ex_layered | ws_ex_transparent | ws_ex_noactivate | ws_ex_toolwindow,
    )


def _dpi_aware() -> None:
    """Draw in physical pixels, the same ones the click uses."""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:  # noqa: BLE001
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass


def draw(canvas, rect: tuple[int, int, int, int]) -> None:  # type: ignore[no-untyped-def]
    """3 x 3 numbered boxes inside ``rect``."""
    canvas.delete("all")
    left, top, width, height = rect
    small = min(width, height) < 240
    line_width = 2 if small else 3
    canvas.create_rectangle(
        left + 1,
        top + 1,
        left + width - 2,
        top + height - 2,
        outline=LINE,
        width=line_width,
    )
    for k in (1, 2):
        x = left + width * k // grid.COLS
        y = top + height * k // grid.ROWS
        canvas.create_line(x, top, x, top + height, fill=LINE, width=line_width)
        canvas.create_line(left, y, left + width, y, fill=LINE, width=line_width)
    radius = 11 if small else 20
    font = ("Segoe UI Semibold", 10 if small else 17)
    for number in range(1, grid.ROWS * grid.COLS + 1):
        cx, cy = grid.centre(grid.cell(rect, number))
        canvas.create_oval(
            cx - radius,
            cy - radius,
            cx + radius,
            cy + radius,
            fill=BADGE,
            outline=LINE,
            width=2,
        )
        canvas.create_text(cx, cy, text=str(number), fill=TEXT, font=font)


def run() -> int:
    from grandpa.frontend.app.launch import claim, release

    if not claim("grid"):
        return 0  # one overlay is enough; it follows the shared state
    try:
        _dpi_aware()
        import tkinter as tk

        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        if sys.platform == "win32":
            root.attributes("-transparentcolor", KEY)
        width, height = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f"{width}x{height}+0+0")
        canvas = tk.Canvas(
            root, bg=KEY, highlightthickness=0, width=width, height=height
        )
        canvas.pack(fill="both", expand=True)
        root.update_idletasks()
        try:
            _no_focus_click_through(int(root.wm_frame(), 16))
        except Exception:  # noqa: BLE001 - still draws; may take a click
            logger.debug("overlay styles not set", exc_info=True)

        shown: list[tuple[int, int, int, int] | None] = [None]

        def tick() -> None:
            state = grid.load()
            if not state.open:
                root.destroy()
                return
            if state.rect != shown[0]:
                draw(canvas, state.rect)
                shown[0] = state.rect
            root.after(POLL_MS, tick)

        tick()
        root.mainloop()
        return 0
    finally:
        release("grid")


if __name__ == "__main__":
    raise SystemExit(run())
