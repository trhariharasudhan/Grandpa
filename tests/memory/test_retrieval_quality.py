"""Retrieval quality tests with a fixed corpus across backends."""

from __future__ import annotations

import pytest

# ---------------------------------------------------------------------------
# Shared corpus
# ---------------------------------------------------------------------------

CORPUS = [
    ("Machine learning automates statistical analysis of data", "ml.md"),
    ("Neural networks are inspired by biological brain structure", "nn.md"),
    ("Python is a popular programming language for data science", "python.md"),
    ("The capital of France is Paris, located on the Seine river", "geo.md"),
    ("Quantum computing uses qubits instead of classical bits", "quantum.md"),
]


def _build_corpus(backend):
    """Insert the fixed corpus into the given backend."""
    for content, source in CORPUS:
        backend.store(content, source=source)


# ---------------------------------------------------------------------------
# Backend factory helpers
# ---------------------------------------------------------------------------








# ---------------------------------------------------------------------------
# Parametrized quality tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("backend_key", ["sqlite", "bm25"])
class TestRetrievalQuality:
    """Retrieval quality assertions that should hold across backends."""










# ---------------------------------------------------------------------------
# SQLite-specific retrieval tests
# ---------------------------------------------------------------------------


class TestSQLiteRetrievalSpecifics:
    """Tests specific to the SQLite FTS5 backend behavior."""







