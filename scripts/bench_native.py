"""Compare Grandpa's Rust parts with the Python ones on this machine.

    .venv\\Scripts\\python.exe scripts\\bench_native.py

Builds a throwaway folder tree (removed afterwards), then times the same
jobs both ways: finding a file by name, and scoring memory vectors.
"""

from __future__ import annotations

import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from grandpa.core import native  # noqa: E402


def _python_find(roots, needle, skip, limit):
    found = []
    for root in roots:
        for current, dirs, names in os.walk(root):
            dirs[:] = [
                d for d in dirs if d.casefold() not in skip and not d.startswith(".")
            ]
            for name in (*names, *dirs):
                if native.name_matches(name, needle):
                    found.append(os.path.join(current, name))
                    if len(found) >= limit:
                        return found
    return found


def _best_of(runs, job):
    best = float("inf")
    for _ in range(runs):
        start = time.perf_counter()
        job()
        best = min(best, time.perf_counter() - start)
    return best


def main() -> int:
    if not native.AVAILABLE:
        print("The Rust module is not installed; nothing to compare.")
        return 1
    print(native.status())
    root = tempfile.mkdtemp(prefix="grandpa-bench-")
    try:
        for d in range(1500):
            folder = os.path.join(root, f"folder{d % 40}", f"sub{d}")
            os.makedirs(folder, exist_ok=True)
            for f in range(30):
                open(os.path.join(folder, f"file{f}.txt"), "w").close()
        open(os.path.join(root, "folder7", "sub1407", "invoice-march.pdf"), "w").close()
        skip = {"node_modules", ".git"}
        rust = _best_of(3, lambda: native.find_files([root], "invoice", skip, 20))
        python = _best_of(3, lambda: _python_find([root], "invoice", skip, 20))
        print(
            f"Find a file in 45,000 files: Rust {rust * 1000:.0f} ms, "
            f"Python {python * 1000:.0f} ms  ({python / rust:.1f}x faster)"
        )
    finally:
        shutil.rmtree(root, ignore_errors=True)

    rng = random.Random(7)
    vectors = [[rng.uniform(-1, 1) for _ in range(768)] for _ in range(3000)]
    query = vectors[0]

    def python_scores():
        return sorted(
            ((i, sum(a * b for a, b in zip(query, v))) for i, v in enumerate(vectors)),
            key=lambda item: -item[1],
        )[:10]

    def rust_pairs():
        return sorted(
            ((i, native.dot(query, v)) for i, v in enumerate(vectors)),
            key=lambda item: -item[1],
        )[:10]

    python = _best_of(3, python_scores)
    pairs = _best_of(3, rust_pairs)
    batch = _best_of(3, lambda: native.top_k(query, vectors, 10))
    print(
        f"Score 3,000 memories: Python {python * 1000:.0f} ms, Rust one by one "
        f"{pairs * 1000:.0f} ms ({python / pairs:.1f}x), Rust all at once "
        f"{batch * 1000:.0f} ms ({python / batch:.1f}x)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
