"""Tests for the Hybrid RRF memory backend."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from grandpa.backend.tools.storage._stubs import MemoryBackend, RetrievalResult

# -- Fake in-memory backend for testing -----------------------------------


class _FakeBackend(MemoryBackend):
    """Minimal in-memory backend for testing hybrid logic."""

    backend_id: str = "fake"

    def __init__(self) -> None:
        self._docs: Dict[str, tuple] = {}

    def store(
        self,
        content: str,
        *,
        source: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        doc_id = uuid.uuid4().hex
        self._docs[doc_id] = (content, source, metadata or {})
        return doc_id

    def retrieve(
        self,
        query: str,
        *,
        top_k: int = 5,
        **kwargs: Any,
    ) -> List[RetrievalResult]:
        # Simple substring match with position-based scoring
        results = []
        for doc_id, (content, source, meta) in self._docs.items():
            if query.lower() in content.lower():
                results.append(
                    RetrievalResult(
                        content=content,
                        score=1.0,
                        source=source,
                        metadata=meta,
                    )
                )
        return results[:top_k]

    def delete(self, doc_id: str) -> bool:
        if doc_id in self._docs:
            del self._docs[doc_id]
            return True
        return False

    def clear(self) -> None:
        self._docs.clear()




# -- RRF unit tests -------------------------------------------------------










# -- HybridMemory integration tests ---------------------------------------
















