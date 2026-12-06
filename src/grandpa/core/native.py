"""Grandpa's fast parts: Rust when it is installed, Python when it is not.

The Rust module (``grandpa_native``, source in ``native/``) does the jobs
where a plain Python loop is slow on a big input:

* :func:`find_files` walks folders on several threads to find files by name.
* :func:`dot` and :func:`top_k` score embedding vectors for memory and
  knowledge search.

Each function here gives the same answer with or without Rust, so nothing
else in Grandpa needs to know which one ran. ``GRANDPA_NO_NATIVE=1`` turns
the Rust side off (for comparing, or if a build misbehaves).
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Sequence
from typing import Any

#: Why the Rust module is not in use, in plain words ("" when it is).
WHY_NOT = ""


def _load() -> Any | None:
    global WHY_NOT
    if os.environ.get("GRANDPA_NO_NATIVE", "").strip().lower() in {"1", "true", "yes"}:
        WHY_NOT = "turned off by GRANDPA_NO_NATIVE"
        return None
    try:
        import grandpa_native  # type: ignore[import-not-found]
    except ModuleNotFoundError:
        WHY_NOT = "not installed"
        return None
    except Exception as exc:  # noqa: BLE001 - installed but cannot load: use Python
        text = str(exc)
        if "Application Control" in text:
            # Windows Smart App Control refuses unsigned native code it has
            # no reputation for. Signing the module is the real fix.
            WHY_NOT = "installed, but Smart App Control blocks it (needs signing)"
        else:
            WHY_NOT = f"installed, but it failed to load: {text}"
        return None
    return grandpa_native


_NATIVE = _load()

#: True when the Rust module is installed and in use.
AVAILABLE = _NATIVE is not None


def status() -> str:
    """One line for ``grandpa doctor``."""
    if _NATIVE is None:
        return f"Python only (Rust module {WHY_NOT})"
    return f"Rust module {getattr(_NATIVE, 'VERSION', '?')} in use"


# --- file search ---------------------------------------------------------------------


def name_matches(name: str, needle: str) -> bool:
    """``needle`` (lower case) inside "name suffix", or every word of it."""
    lower = name.casefold()
    dot_at = lower.rfind(".")
    suffix = lower[dot_at:] if dot_at > 0 else ""
    haystack = f"{lower} {suffix}"
    if needle in haystack:
        return True
    terms = needle.split()
    return bool(terms) and all(term in haystack for term in terms)


def find_files(
    roots: Sequence[str], needle: str, skip_dirs: Iterable[str], limit: int
) -> list[str]:
    """Paths under ``roots`` whose file or folder name matches ``needle``.

    Folders in ``skip_dirs`` or starting with "." are not entered; at most
    ``limit`` paths come back, in no particular order.
    """
    needle = needle.strip().casefold()
    skip = sorted({name.casefold() for name in skip_dirs})
    if not needle or not roots or limit <= 0:
        return []
    if _NATIVE is not None:
        return list(_NATIVE.find_files(list(roots), needle, skip, limit))
    found: list[str] = []
    for root in roots:
        for current, dirs, names in os.walk(root):
            dirs[:] = [
                d for d in dirs if d.casefold() not in skip and not d.startswith(".")
            ]
            for name in (*names, *dirs):
                if name_matches(name, needle):
                    found.append(os.path.join(current, name))
                    if len(found) >= limit:
                        return found
    return found


# --- vectors -------------------------------------------------------------------------


def dot(left: Sequence[float], right: Sequence[float]) -> float:
    """Dot product (cosine similarity for normalised vectors); 0.0 when the
    lengths differ or one is empty."""
    if not left or len(left) != len(right):
        return 0.0
    if _NATIVE is not None:
        return float(_NATIVE.dot(left, right))
    return float(sum(a * b for a, b in zip(left, right, strict=True)))


def top_k(
    query: Sequence[float], vectors: Sequence[Sequence[float]], k: int
) -> list[tuple[int, float]]:
    """The ``k`` best ``(index, score)`` pairs, best first; vectors of another
    length are skipped."""
    if not query or k <= 0:
        return []
    if _NATIVE is not None:
        return [(int(i), float(s)) for i, s in _NATIVE.top_k(query, vectors, k)]
    scored = [
        (i, float(sum(a * b for a, b in zip(query, v, strict=True))))
        for i, v in enumerate(vectors)
        if len(v) == len(query)
    ]
    scored.sort(key=lambda item: (-item[1], item[0]))
    return scored[:k]


__all__ = ["AVAILABLE", "dot", "find_files", "name_matches", "status", "top_k"]
