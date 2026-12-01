"""Parametrized storage tests across all memory backends."""

from __future__ import annotations

import pytest

# ---------------------------------------------------------------------------
# Backend factory helpers
# ---------------------------------------------------------------------------








# ---------------------------------------------------------------------------
# Core backends (always available)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("backend_key", ["sqlite", "bm25"])
class TestStorageSuiteCore:
    """Storage operations that must pass for guaranteed-available backends."""












# ---------------------------------------------------------------------------
# Optional backends (may need extra dependencies)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("backend_key", ["faiss", "colbert", "hybrid"])
class TestStorageSuiteOptional:
    """Same core operations for backends that require optional dependencies."""



