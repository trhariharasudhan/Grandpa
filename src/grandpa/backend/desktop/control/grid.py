"""The orb's screen grid ("spider web"): click anywhere by saying numbers.

Like Windows Voice Access's mouse grid. "show grid" lays a 3 x 3 numbered
grid over the screen; saying a number (1-9) zooms into that box, which gets
its own 3 x 3 grid; "click 5" clicks the middle of box 5 ("click" alone: the
middle of the current box). "right click 5", "double click 5", "back",
"close grid".

This module is the grid's memory and maths, with no window: the state lives in
``~/.grandpa/runtime/grid.json`` so the overlay process
(``frontend/ui/screen_grid.py``) and the orb share it. The click itself is an
``automation`` spec (``click_at|x,y,button,clicks``) and goes through the
action layer's input gate like every other synthetic input.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROWS = COLS = 3
MIN_BOX = 12  # px: no zooming below this; say "click"
IDLE_SECONDS = 120  # the grid closes itself when unused this long

NUMBER_WORDS = {
    "one": 1, "won": 1, "two": 2, "to": 2, "too": 2, "three": 3, "tree": 3,
    "four": 4, "for": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "ate": 8,
    "nine": 9,
}  # fmt: skip


@dataclass
class GridState:
    """Where the grid is: the box being shown, and the boxes zoomed out of."""

    open: bool = False
    rect: tuple[int, int, int, int] = (0, 0, 0, 0)  # left, top, width, height
    history: list[tuple[int, int, int, int]] = field(default_factory=list)
    touched: float = 0.0

    def to_json(self) -> dict[str, Any]:
        return {
            "open": self.open,
            "rect": list(self.rect),
            "history": [list(r) for r in self.history],
            "touched": self.touched,
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> GridState:
        def rect(value: Any) -> tuple[int, int, int, int]:
            a, b, c, d = (int(v) for v in value)
            return a, b, c, d

        return cls(
            open=bool(data.get("open")),
            rect=rect(data.get("rect", (0, 0, 0, 0))),
            history=[rect(r) for r in data.get("history", [])],
            touched=float(data.get("touched", 0.0)),
        )


def state_path() -> Path:
    return Path.home() / ".grandpa" / "runtime" / "grid.json"


def load(now: float | None = None) -> GridState:
    """The grid, closed if it has sat unused for IDLE_SECONDS."""
    try:
        state = GridState.from_json(
            json.loads(state_path().read_text(encoding="utf-8"))
        )
    except (OSError, ValueError, TypeError):
        return GridState()
    now = time.time() if now is None else now
    if state.open and now - state.touched > IDLE_SECONDS:
        state.open = False
    return state


def save(state: GridState) -> None:
    state.touched = time.time()
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state.to_json()), encoding="utf-8")
    os.replace(tmp, path)


def cell(rect: tuple[int, int, int, int], number: int) -> tuple[int, int, int, int]:
    """Box ``number`` (1-9, reading order) of ``rect``."""
    if not 1 <= number <= ROWS * COLS:
        raise ValueError("Say a number from 1 to 9.")
    left, top, width, height = rect
    row, col = divmod(number - 1, COLS)
    x0 = left + width * col // COLS
    x1 = left + width * (col + 1) // COLS
    y0 = top + height * row // ROWS
    y1 = top + height * (row + 1) // ROWS
    return x0, y0, x1 - x0, y1 - y0


def centre(rect: tuple[int, int, int, int]) -> tuple[int, int]:
    left, top, width, height = rect
    return left + width // 2, top + height // 2


def screen_rect() -> tuple[int, int, int, int]:
    """The primary screen in physical pixels (what the click uses)."""
    try:
        import ctypes

        user32 = ctypes.windll.user32
        try:
            user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass
        return 0, 0, int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))
    except Exception:  # noqa: BLE001 - off Windows (tests)
        return 0, 0, 1920, 1080


# --- what the user said ---------------------------------------------------------

_SHOW = {
    "show grid", "show the grid", "open grid", "open the grid", "mouse grid",
    "show mouse grid", "grid", "spider web", "show spider web", "show web",
    "show the web", "web grid", "show numbers on screen",
}  # fmt: skip
_CLOSE = {
    "close grid",
    "hide grid",
    "close the grid",
    "hide the grid",
    "cancel grid",
    "stop grid",
    "close web",
    "hide web",
}
_BACK = {"back", "go back", "zoom out", "previous", "undo"}
_NUMBER = r"(\d|one|won|two|to|too|three|tree|four|for|five|six|seven|eight|ate|nine)"
_CLICK = re.compile(
    rf"(right |double |left )?click(?: (?:on |box |number )?{_NUMBER})?"
)
_ZOOM = re.compile(rf"(?:grid |box |number |zoom (?:in )?(?:to |on )?)?{_NUMBER}")


def _number(word: str) -> int:
    return int(word) if word.isdigit() else NUMBER_WORDS[word]


@dataclass(frozen=True)
class GridCommand:
    action: str  # show | close | back | zoom | click
    number: int | None = None
    button: str = "left"
    clicks: int = 1


def parse(command: str, *, grid_open: bool) -> GridCommand | None:
    """A grid command, or None. Numbers and clicks count only while it is open."""
    text = re.sub(r"[?!.,]+", "", command.strip().casefold())
    text = re.sub(r"\s+", " ", text)
    if text in _SHOW:
        return GridCommand("show")
    if not grid_open:
        return None
    if text in _CLOSE:
        return GridCommand("close")
    if text in _BACK:
        return GridCommand("back")
    match = _CLICK.fullmatch(text)
    if match:
        kind = (match.group(1) or "").strip()
        number = _number(match.group(2)) if match.group(2) else None
        return GridCommand(
            "click",
            number,
            button="right" if kind == "right" else "left",
            clicks=2 if kind == "double" else 1,
        )
    match = _ZOOM.fullmatch(text)
    if match:
        return GridCommand("zoom", _number(match.group(1)))
    return None


def is_open() -> bool:
    return load().open


# --- doing it ------------------------------------------------------------------------


def show() -> GridState:
    state = GridState(open=True, rect=screen_rect(), history=[])
    save(state)
    return state


def close() -> None:
    state = load()
    state.open = False
    save(state)


def zoom(number: int) -> GridState:
    state = load()
    if not state.open:
        raise ValueError("The grid is not open. Say 'show grid'.")
    inner = cell(state.rect, number)
    if inner[2] < MIN_BOX or inner[3] < MIN_BOX:
        raise ValueError("That's as small as it goes. Say 'click'.")
    state.history.append(state.rect)
    state.rect = inner
    save(state)
    return state


def back() -> GridState:
    state = load()
    if state.history:
        state.rect = state.history.pop()
    save(state)
    return state


def click_spec(command: GridCommand) -> str:
    """The automation spec for a grid click; closes the grid first."""
    state = load()
    if not state.open:
        raise ValueError("The grid is not open. Say 'show grid'.")
    target = cell(state.rect, command.number) if command.number else state.rect
    x, y = centre(target)
    close()
    return f"click_at|{x},{y},{command.button},{command.clicks}"


__all__ = [
    "GridCommand",
    "GridState",
    "back",
    "cell",
    "centre",
    "click_spec",
    "close",
    "is_open",
    "load",
    "parse",
    "show",
    "zoom",
]
