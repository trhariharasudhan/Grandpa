"""Apply a unified diff to one file, with a backup first.

Used by the coding agent after the user approved a change. Each hunk's
context and removed lines must match the file exactly, at or near the line
the hunk names; otherwise nothing is written.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_SEARCH_WINDOW = 50


@dataclass
class PatchOutcome:
    success: bool
    content: str
    metadata: dict = field(default_factory=dict)


@dataclass
class _Hunk:
    start: int
    old: list[str]
    new: list[str]


def _hunks(diff: str) -> list[_Hunk]:
    hunks: list[_Hunk] = []
    current: _Hunk | None = None
    for line in diff.splitlines():
        header = _HEADER.match(line)
        if header:
            current = _Hunk(int(header.group(1)), [], [])
            hunks.append(current)
            continue
        if current is None or line.startswith(("---", "+++", "\\")):
            continue
        tag, text = (line[:1], line[1:]) if line else (" ", "")
        if tag in (" ", "-"):
            current.old.append(text)
        if tag in (" ", "+"):
            current.new.append(text)
    if not hunks:
        raise ValueError("no @@ hunks in the patch")
    return hunks


def _find(lines: list[str], old: list[str], near: int) -> int:
    if not old:
        return max(0, min(near, len(lines)))
    for offset in range(_SEARCH_WINDOW + 1):
        for start in (near + offset, near - offset):
            if (
                0 <= start <= len(lines) - len(old)
                and lines[start : start + len(old)] == old
            ):
                return start
    raise ValueError(f"hunk at line {near + 1} does not match the file")


def apply_unified_diff(text: str, diff: str) -> tuple[str, int]:
    """The patched text and the number of hunks applied."""
    lines = text.split("\n")
    shift = 0
    hunks = _hunks(diff)
    for hunk in hunks:
        at = _find(lines, hunk.old, hunk.start - 1 + shift)
        lines[at : at + len(hunk.old)] = hunk.new
        shift += len(hunk.new) - len(hunk.old)
    return "\n".join(lines), len(hunks)


def patch_file(path: str | Path, diff: str, *, backup: bool = True) -> PatchOutcome:
    from grandpa.core.security.protect import is_secret_file

    target = Path(path)
    if is_secret_file(target):
        return PatchOutcome(False, f"{target} is a sensitive file; not changed.")
    try:
        original = target.read_text(encoding="utf-8")
        patched, count = apply_unified_diff(original, diff)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return PatchOutcome(False, f"Patch not applied: {exc}")
    metadata: dict = {"path": str(target.resolve()), "hunks_applied": count}
    if backup:
        copy = target.with_name(target.name + ".bak")
        shutil.copy2(target, copy)
        metadata["backup_path"] = str(copy)
    target.write_text(patched, encoding="utf-8")
    return PatchOutcome(True, f"Patch applied ({count} hunk(s)).", metadata)


__all__ = ["PatchOutcome", "apply_unified_diff", "patch_file"]
