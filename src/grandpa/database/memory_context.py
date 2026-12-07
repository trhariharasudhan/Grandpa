"""Local personal memory and recent activity for Grandpa.

This module is intentionally small and local-first. It stores user-approved
facts and assistant activity in SQLite under the Grandpa config directory and
does not call external services. The only network call is to the *local*
Ollama daemon for embeddings (``odin-memory`` / ``nomic-embed-text``), so
memories match by meaning; when Ollama is unreachable it falls back to the
offline hashed bag-of-words below.
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import sqrt
from pathlib import Path
from typing import Any, Iterator

from grandpa.core.config import DEFAULT_CONFIG_DIR
from grandpa.database.memory_recovery import (
    recover_sqlite_database,
    validate_sqlite_connection,
)

# Canonical owner for conversational personal facts and activity.  The
# ``grandpa.database.core`` package remains a structured-memory compatibility backend.
CANONICAL_PERSONAL_MEMORY_DB = DEFAULT_CONFIG_DIR / "personal_memory.db"
DEFAULT_MEMORY_DB = CANONICAL_PERSONAL_MEMORY_DB
SEMANTIC_DIMENSIONS = 128
SEMANTIC_MODEL = "grandpa-local-semantic-v1"
SEMANTIC_MIN_CONFIDENCE = 0.18
#: ``auto`` (default) uses the local Ollama embedding model when it is
#: installed and reachable, else the hash; ``hash`` never calls Ollama.
MEMORY_EMBEDDER_ENV = "GRANDPA_MEMORY_EMBEDDER"
_OLLAMA_PROBE_TIMEOUT_S = 1.5
_OLLAMA_EMBED_TIMEOUT_S = 8.0
_OLLAMA_PROBE_TTL_S = 60.0
#: Cosine below which two texts are unrelated for nomic-embed-text: unrelated
#: sentences still score ~0.35-0.45, so raw cosine is rescaled from this floor
#: to keep 0 meaning "unrelated" like the hash. Not yet calibrated on
#: Windows; ``grandpa memory recall-test --backend personal`` measures it.
OLLAMA_SIMILARITY_FLOOR = 0.4
#: A memory whose meaning matches at least this well is relevant context even
#: when it shares no words with the question.
SEMANTIC_CONTEXT_MIN_SCORE = 0.3
logger = logging.getLogger(__name__)
SENSITIVE_PATTERN = re.compile(
    r"\b(password|passcode|credential|secret|token|api\s*key|credit\s*card|"
    r"card\s*number|cvv|otp|pin|private\s*key|seed\s*phrase)\b",
    re.IGNORECASE,
)
_PERSONAL_FACT_PATTERNS = (
    re.compile(
        r"^my\s+(?P<key>name|nickname|birthday|hometown|favou?rite\s+[a-z][a-z0-9]*"
        r"(?:\s+[a-z][a-z0-9]*){0,3}|"
        r"preferred\s+(?:browser|editor|language)|timezone|location|profession|"
        r"role|pronouns|job|college|school)\s+is\s+(?P<value>.+)$",
        re.IGNORECASE,
    ),
    re.compile(r"^my\s+project(?:\s+name)?\s+is\s+(?P<value>.+)$", re.IGNORECASE),
)
#: The people in the user's life: "my sister's name is Priya".
_RELATION_NAME = re.compile(
    r"^my\s+(?P<who>(?:best\s+)?friend|sister|brother|mother|mom|mum|amma|father|"
    r"dad|appa|wife|husband|son|daughter|boss|manager|teacher|partner|"
    r"girlfriend|boyfriend|grandmother|grandfather|uncle|aunt|cousin)"
    r"(?:'s|\u2019s|s)?\s+name\s+is\s+(?P<value>.+)$",
    re.IGNORECASE,
)
#: Plain first-person statements: "I live in Bengaluru", "call me Captain".
_FIRST_PERSON_FACTS = (
    (
        re.compile(r"^i\s+live\s+in\s+(?P<value>.+)$", re.IGNORECASE),
        "people",
        "location",
    ),
    (
        re.compile(r"^i\s+work\s+(?:at|for|in)\s+(?P<value>.+)$", re.IGNORECASE),
        "people",
        "workplace",
    ),
    (
        re.compile(
            r"^i\s+(?:work|am\s+working)\s+as\s+(?:an?\s+)?(?P<value>.+)$",
            re.IGNORECASE,
        ),
        "people",
        "profession",
    ),
    (
        re.compile(
            r"^(?:you\s+can\s+|please\s+)?call\s+me\s+(?P<value>.+)$", re.IGNORECASE
        ),
        "people",
        "preferred_name",
    ),
    (
        re.compile(r"^i\s+was\s+born\s+on\s+(?P<value>.+)$", re.IGNORECASE),
        "people",
        "birthday",
    ),
)
#: British and American spellings meet in one key, so "favourite colour" is
#: found by "favorite color" and back again.
_SPELLINGS = {"favourite": "favorite", "colour": "color", "colours": "colors"}
_PEOPLE_KEYS = {
    "name",
    "nickname",
    "pronouns",
    "birthday",
    "hometown",
    "preferred_name",
    "location",
    "workplace",
    "profession",
}


#: Words a question uses for a fact stored under a different key:
#: "where do I live?" finds location, "where do I work?" finds workplace.
_KEY_WORDS = {
    "location": "live lives living stay city town place",
    "workplace": "work works working company office job",
    "profession": "work job do occupation",
    "preferred_name": "call name",
    "birthday": "born birth date",
    "hometown": "from native place",
}


def _same_spelling(text: str) -> str:
    return re.sub(
        r"[a-z]+",
        lambda m: _SPELLINGS.get(m.group(0), m.group(0)),
        text.casefold(),
    )


#: "what is my ...", "who do I ...", "when did we ..." -- a question about the
#: user's own facts, which must get "I don't know" rather than a guess.
_PERSONAL_QUESTION = re.compile(
    r"^\s*(what|who|where|when|which|how|do|did|am|is|are)\b.*\b(my|i|we|our|me)\b",
    re.IGNORECASE,
)
_MEMORY_QUERY_STOP_WORDS = {
    # question words: they ask, they are not what is asked about
    "where",
    "when",
    "which",
    "should",
    "would",
    "could",
    "does",
    "you",
    "a",
    "about",
    "am",
    "an",
    "are",
    "do",
    "does",
    "i",
    "is",
    "me",
    "my",
    "of",
    "the",
    "what",
    "you",
}

MEMORY_CATEGORY_ALIASES: dict[str, set[str]] = {
    "project": {"project", "assistant", "ai", "app", "building", "working", "work"},
    "preferences": {"prefer", "preferred", "preference", "like", "default"},
    "apps_tools": {
        "app",
        "apps",
        "tool",
        "tools",
        "editor",
        "coding",
        "code",
        "vscode",
        "browser",
    },
    "routines": {"routine", "routines", "reminder", "reminders", "schedule"},
    "people": {"person", "people", "friend", "family", "team", "client"},
    "work_context": {"work", "task", "context", "recent", "lately"},
    "note": {"note", "memory", "remembered", "fact"},
}

TOKEN_ALIASES: dict[str, set[str]] = {
    "ai": {"assistant", "project", "app"},
    "assistant": {"ai", "project", "app", "grandpa"},
    "app": {"application", "project", "assistant", "tool"},
    "building": {"project", "working", "creating"},
    "coding": {"code", "editor", "tool", "vscode"},
    "code": {"coding", "editor", "vscode", "vs"},
    "editor": {"coding", "code", "vscode", "tool"},
    "prefer": {"preferred", "preference", "use"},
    "preferred": {"prefer", "preference", "use"},
    "project": {"assistant", "building", "work"},
    "tool": {"app", "editor", "coding"},
    "use": {"uses", "prefer", "tool"},
    "uses": {"use", "prefer", "tool"},
    "vscode": {"vs", "code", "editor", "coding"},
    "vs": {"vscode", "code", "editor"},
    "work": {"project", "lately", "context"},
    "working": {"project", "building", "lately"},
}


@dataclass(frozen=True)
class MemoryCommandResult:
    status: str
    kind: str
    target: str | None
    message: str
    tts_text: str | None = None
    should_fallback: bool = False


class MemoryStore:
    """SQLite-backed personal memory store."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(
            db_path or os.getenv("GRANDPA_PERSONAL_MEMORY_DB") or DEFAULT_MEMORY_DB
        )
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._closed = False
        self._init_db()

    def _open_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self._closed:
            raise RuntimeError("MemoryStore is closed")
        conn: sqlite3.Connection | None = None
        try:
            conn = self._open_connection()
            validate_sqlite_connection(conn)
        except sqlite3.DatabaseError:
            if conn is not None:
                conn.close()
            recover_sqlite_database(self.db_path)
            self._create_schema()
            conn = self._open_connection()
        try:
            yield conn
        except Exception:
            conn.rollback()
            raise
        else:
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        if self._has_invalid_header():
            recover_sqlite_database(self.db_path)
        try:
            self._create_schema()
        except sqlite3.DatabaseError:
            recover_sqlite_database(self.db_path)
            self._create_schema()

    def _has_invalid_header(self) -> bool:
        if not self.db_path.exists() or self.db_path.stat().st_size == 0:
            return False
        with self.db_path.open("rb") as handle:
            return handle.read(16) != b"SQLite format 3\x00"

    def _create_schema(self) -> None:
        conn = self._open_connection()
        try:
            validate_sqlite_connection(conn)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    category TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'chat',
                    UNIQUE(category, key)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS activity (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at REAL NOT NULL,
                    category TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target TEXT,
                    detail TEXT,
                    status TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memory_embeddings (
                    memory_id INTEGER PRIMARY KEY,
                    updated_at REAL NOT NULL,
                    model TEXT NOT NULL,
                    dimensions INTEGER NOT NULL,
                    embedding TEXT NOT NULL,
                    text TEXT NOT NULL,
                    metadata TEXT NOT NULL DEFAULT '{}',
                    FOREIGN KEY(memory_id) REFERENCES memories(id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_activity_created "
                "ON activity(created_at)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_memory_lookup "
                "ON memories(category, key)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_memory_embedding_model "
                "ON memory_embeddings(model)"
            )
            conn.commit()
        finally:
            conn.close()

    def close(self) -> None:
        """Prevent new connections; active operation handles close themselves."""

        self._closed = True

    def __enter__(self) -> "MemoryStore":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def remember(
        self,
        category: str,
        key: str,
        value: str,
        *,
        source: str = "chat",
    ) -> None:
        now = time.time()
        # Embed before the transaction so a slow Ollama never holds the lock.
        embedder = active_memory_embedder()
        text = _memory_embedding_text(
            {"category": category, "key": key, "value": value}
        )
        try:
            vector = _embed_texts([text], embedder)[0]
        except EmbedderUnavailable:
            embedder = HASH_EMBEDDER
            vector = _embed_text(text)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO memories(created_at, updated_at, category, key, value, source)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(category, key)
                DO UPDATE SET updated_at=excluded.updated_at,
                              value=excluded.value,
                              source=excluded.source
                """,
                (now, now, category, key, value, source),
            )
            row = conn.execute(
                "SELECT id, updated_at FROM memories WHERE category = ? AND key = ?",
                (category, key),
            ).fetchone()
            if row:
                item = {
                    "id": row["id"],
                    "updated_at": row["updated_at"],
                    "category": category,
                    "key": key,
                    "value": value,
                    "source": source,
                }
                self._store_embedding(conn, item, embedder, vector)

    def forget(self, query: str) -> int:
        clean_query = query.strip()
        needle = f"%{clean_query.lower()}%"
        if not clean_query or clean_query.lower() in {"all", "everything"}:
            with self._connect() as conn:
                conn.execute("DELETE FROM memory_embeddings")
                cur = conn.execute("DELETE FROM memories")
                return cur.rowcount
        with self._connect() as conn:
            if clean_query.isdigit():
                conn.execute(
                    "DELETE FROM memory_embeddings WHERE memory_id = ?",
                    (int(clean_query),),
                )
                cur = conn.execute(
                    "DELETE FROM memories WHERE id = ?", (int(clean_query),)
                )
                return cur.rowcount
            rows = conn.execute(
                """
                SELECT id FROM memories
                WHERE lower(category) LIKE ?
                   OR lower(key) LIKE ?
                   OR replace(lower(key), '_', ' ') LIKE ?
                   OR lower(value) LIKE ?
                """,
                (needle, needle, needle, needle),
            ).fetchall()
            memory_ids = [row["id"] for row in rows]
            if memory_ids:
                placeholders = ",".join("?" for _ in memory_ids)
                conn.execute(
                    f"DELETE FROM memory_embeddings WHERE memory_id IN ({placeholders})",
                    memory_ids,
                )
            cur = conn.execute(
                """
                DELETE FROM memories
                WHERE lower(category) LIKE ?
                   OR lower(key) LIKE ?
                   OR replace(lower(key), '_', ' ') LIKE ?
                   OR lower(value) LIKE ?
                """,
                (needle, needle, needle, needle),
            )
            return cur.rowcount

    def clear_all(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM memory_embeddings")
            conn.execute("DELETE FROM memories")
            conn.execute("DELETE FROM activity")

    def list_memories(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, updated_at, category, key, value, source
                FROM memories
                ORDER BY updated_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [_row_to_dict(row) for row in rows]

    def search_memories(
        self,
        query: str,
        limit: int = 8,
        *,
        category: str | None = None,
        min_confidence: float = SEMANTIC_MIN_CONFIDENCE,
    ) -> list[dict[str, Any]]:
        query_tokens = _expanded_tokens(query)
        candidates = self.list_memories(limit=250)
        if category and category != "all":
            candidates = [item for item in candidates if item["category"] == category]
        embedder = active_memory_embedder()
        try:
            self._ensure_embeddings(candidates, embedder)
            query_embedding = _embed_texts([query], embedder, kind="query")[0]
        except EmbedderUnavailable:
            embedder = HASH_EMBEDDER
            self._ensure_embeddings(candidates, embedder)
            query_embedding = _embed_text(query)
        embeddings = self._load_embeddings(candidates, embedder)
        habit_scores = self._habit_scores(candidates)
        inferred_categories = _infer_query_categories(query)
        scored: list[tuple[float, float, dict[str, Any]]] = []
        for item in candidates:
            haystack = f"{item['category']} {item['key']} {item['value']}"
            tokens = _expanded_tokens(haystack)
            overlap = len(query_tokens & tokens)
            direct = 1 if query.lower() in haystack.lower() else 0
            category_hint = 1 if item["category"] in inferred_categories else 0
            embedding = embeddings.get(int(item["id"]))
            semantic = (
                _similarity(query_embedding, embedding, embedder) if embedding else 0.0
            )
            lexical = min(1.0, overlap / max(1, len(query_tokens)))
            confidence = max(semantic, lexical * 0.72, direct * 0.95)
            confidence = min(1.0, confidence + category_hint * 0.12)
            if inferred_categories and not category_hint and not direct:
                confidence *= 0.45
            confidence = min(1.0, confidence + habit_scores.get(int(item["id"]), 0.0))
            if confidence >= min_confidence or direct or overlap >= 2:
                enriched = dict(item)
                enriched["score"] = round(confidence, 4)
                enriched["relevance_score"] = round(confidence, 4)
                enriched["match_type"] = (
                    "semantic" if semantic >= lexical else "keyword"
                )
                enriched["semantic_score"] = round(semantic, 4)
                enriched["embedding_model"] = embedder.model
                scored.append((confidence, float(item["updated_at"]), enriched))
        scored.sort(key=lambda pair: (pair[0], pair[1]), reverse=True)
        return [item for _, _, item in scored[:limit]]

    def semantic_status(self) -> dict[str, Any]:
        with self._connect() as conn:
            memories = conn.execute(
                "SELECT COUNT(*) AS count FROM memories"
            ).fetchone()["count"]
            embeddings = conn.execute(
                "SELECT COUNT(*) AS count FROM memory_embeddings"
            ).fetchone()["count"]
        embedder = active_memory_embedder()
        return {
            "enabled": True,
            "backend": "local-sqlite",
            "embedding_model": embedder.model,
            "meaning_based": embedder.is_semantic,
            "dimensions": None if embedder.is_semantic else SEMANTIC_DIMENSIONS,
            "memories": memories,
            "embeddings": embeddings,
            "local_only": True,
        }

    def record_activity(
        self,
        category: str,
        action: str,
        target: str | None,
        detail: str | None,
        status: str,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO activity(created_at, category, action, target, detail, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (time.time(), category, action, target, detail, status),
            )

    def list_activity(
        self,
        *,
        limit: int = 50,
        since: float | None = None,
        category: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if since is not None:
            clauses.append("created_at >= ?")
            params.append(since)
        if category:
            clauses.append("category = ?")
            params.append(category)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT id, created_at, category, action, target, detail, status
                FROM activity
                {where}
                ORDER BY created_at DESC
                LIMIT ?
                """,
                params,
            ).fetchall()
        return [_row_to_dict(row) for row in rows]

    def _store_embedding(
        self,
        conn: sqlite3.Connection,
        item: dict[str, Any],
        embedder: MemoryEmbedder | None = None,
        vector: list[float] | None = None,
    ) -> None:
        embedder = embedder or HASH_EMBEDDER
        text = _memory_embedding_text(item)
        embedding = vector if vector is not None else _embed_text(text)
        source = "ollama" if embedder.is_semantic else "local"
        conn.execute(
            """
            INSERT INTO memory_embeddings(
                memory_id, updated_at, model, dimensions, embedding, text, metadata
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(memory_id)
            DO UPDATE SET updated_at=excluded.updated_at,
                          model=excluded.model,
                          dimensions=excluded.dimensions,
                          embedding=excluded.embedding,
                          text=excluded.text,
                          metadata=excluded.metadata
            """,
            (
                item["id"],
                item["updated_at"],
                embedder.model,
                len(embedding),
                _serialize_vector(embedding),
                text,
                f'{{"source":"{source}"}}',
            ),
        )

    def _ensure_embeddings(
        self, items: list[dict[str, Any]], embedder: MemoryEmbedder | None = None
    ) -> None:
        """(Re-)embed rows that are new, edited, or from another model.

        Raises :class:`EmbedderUnavailable` before writing anything when
        Ollama fails, so the caller can fall back to the hash cleanly.
        """
        embedder = embedder or HASH_EMBEDDER
        if not items:
            return
        ids = [int(item["id"]) for item in items]
        placeholders = ",".join("?" for _ in ids)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT memory_id, updated_at, model FROM memory_embeddings "
                f"WHERE memory_id IN ({placeholders})",
                ids,
            ).fetchall()
        current = {
            int(row["memory_id"]): (float(row["updated_at"]), str(row["model"]))
            for row in rows
        }
        stale = [
            item
            for item in items
            if current.get(int(item["id"]))
            != (float(item["updated_at"]), embedder.model)
        ]
        if not stale:
            return
        vectors = _embed_texts(
            [_memory_embedding_text(item) for item in stale], embedder
        )
        with self._connect() as conn:
            for item, vector in zip(stale, vectors):
                self._store_embedding(conn, item, embedder, vector)

    def _load_embeddings(
        self, items: list[dict[str, Any]], embedder: MemoryEmbedder | None = None
    ) -> dict[int, list[float]]:
        """Load all candidate vectors in one query instead of one query per result."""
        embedder = embedder or HASH_EMBEDDER
        if not items:
            return {}
        ids = [int(item["id"]) for item in items]
        placeholders = ",".join("?" for _ in ids)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT memory_id, embedding FROM memory_embeddings "
                f"WHERE model = ? AND memory_id IN ({placeholders})",
                [embedder.model, *ids],
            ).fetchall()
        dimensions = None if embedder.is_semantic else SEMANTIC_DIMENSIONS
        vectors: dict[int, list[float]] = {}
        for row in rows:
            try:
                vectors[int(row["memory_id"])] = _deserialize_vector(
                    row["embedding"], dimensions
                )
            except ValueError:
                continue
        return vectors

    @staticmethod
    def _habit_scores(items: list[dict[str, Any]]) -> dict[int, float]:
        """Score candidates from one cached habit snapshot."""
        try:
            from grandpa.ai.core_ai_brain import BrainStore

            habits = BrainStore().habits(limit=50)
        except Exception:
            return {}
        scores: dict[int, float] = {}
        habit_tokens = [
            (
                set(
                    re.findall(r"[a-z0-9]+", f"{habit['key']} {habit['label']}".lower())
                ),
                min(0.12, 0.03 * int(habit["count"])),
            )
            for habit in habits
        ]
        for item in items:
            text = f"{item['category']} {item['key']} {item['value']}"
            tokens = {
                token
                for token in re.findall(r"[a-z0-9]+", text.lower())
                if len(token) > 1
            }
            score = sum(
                weight
                for candidate_tokens, weight in habit_tokens
                if tokens & candidate_tokens
            )
            scores[int(item["id"])] = min(score, 0.3)
        return scores


MEMORY_ACTIONS: tuple[str, ...] = (
    "remember",
    "forget",
    "clear",
    "recall",
    "profile",
    "preferences",
    "projects",
    "project_name",
    "attribute",
    "apps_today",
    "recent_activity",
    "continue_project",
)
"""Everything ``handle_memory_command``'s regexes can decide to do.

This is the vocabulary the action layer catalogues. It exists because memory
was the first domain migrated that had no structured seam of its own -- the
dispatcher did the work inline.
"""


def execute_memory_action(
    action: str,
    *,
    store: MemoryStore | None = None,
    subject: str = "",
) -> MemoryCommandResult:
    """Perform one memory operation, already parsed.

    Extracted from ``handle_memory_command`` so something other than a regex
    can reach these. The bodies are unchanged.
    """
    store = store or MemoryStore()
    if action == "remember":
        return _remember_fact(store, subject)
    if action == "forget":
        return _forget_matching(store, subject)
    if action == "clear":
        store.clear_all()
        message = "I cleared Grandpa's local personal memory and recent activity."
        return MemoryCommandResult("handled", "memory", "clear", message, message)
    if action == "recall":
        return _recall(store, subject)
    if action == "profile":
        return _profile_recall(store)
    if action == "preferences":
        return _preference_recall(store)
    if action == "projects":
        return _project_recall(store)
    if action == "project_name":
        return _recall_specific(
            store, "project", "project", "I do not know your project yet."
        )
    if action == "attribute":
        return _recall_personal_attribute(store, subject)
    if action == "apps_today":
        return _apps_opened_today(store)
    if action == "recent_activity":
        return _recent_activity(store)
    if action == "continue_project":
        return _continue_project(store, subject)
    return MemoryCommandResult(
        "unsupported", "memory", action, "That memory action is not supported."
    )


def _forget_matching(store: MemoryStore, target: str) -> MemoryCommandResult:
    """The body that used to sit inline in handle_memory_command."""
    removed = store.forget(target)
    if not removed:
        normalized_target = re.sub(r"^(my|the|a|an)\s+", "", target, flags=re.I).strip()
        if normalized_target != target:
            removed = store.forget(normalized_target)
    message = (
        f"I forgot {removed} matching memory item{'s' if removed != 1 else ''}."
        if removed
        else "I did not find a matching memory to forget."
    )
    return MemoryCommandResult("handled", "memory", target, message, message)


def parse_memory_command(original_text: str) -> tuple[str, str] | None:
    """Decide which memory action a phrase asks for, or ``None``.

    Lifted out of ``handle_memory_command`` unchanged. Every branch below
    decided from the text alone already -- none of them consulted the store --
    which is what made the split possible without touching behaviour.

    Returns ``(action, subject)`` where subject is the fact, query, attribute or
    topic the action needs, and "" for the actions that take nothing.
    """
    original = original_text.strip()
    if not original:
        return None
    lower = original.lower().strip(" ?!.")

    remember_match = re.match(
        r"^(please\s+)?remember\s+(?:that\s+)?(.+)$", original, re.I
    )
    if remember_match:
        return "remember", remember_match.group(2).strip()

    forget_match = re.match(r"^(please\s+)?forget\s+(?:that\s+)?(.+)$", original, re.I)
    if forget_match:
        return "forget", forget_match.group(2).strip()

    if lower in {
        "clear memory",
        "clear my memory",
        "delete memory",
        "delete my memory",
    }:
        return "clear", ""

    if lower.startswith("what do you remember"):
        query = re.sub(r"^what do you remember\s*(about|for)?\s*", "", lower).strip()
        if query in {"me", "myself", "about me"}:
            return "profile", ""
        return "recall", query or original

    if lower in {
        "what do you know about me",
        "what do you know about me so far",
        "summarize my memory",
        "summarise my memory",
    }:
        return "profile", ""

    if lower in {
        "summarize my preferences",
        "summarise my preferences",
        "what are my preferences",
        "what do i prefer",
    }:
        return "preferences", ""

    if lower in {
        "what projects am i working on",
        "what project am i working on",
        "what am i working on",
    }:
        return "projects", ""

    project_questions = {
        "what is my project",
        "what is my project name",
        "what's my project",
        "what's my project name",
    }
    if lower in project_questions:
        return "project_name", ""

    # Whole words in a short question only. This matched "project" and "my"
    # anywhere in the text, so a long message (an attached file mentioning
    # "pyproject" and "mypy") was answered with "I do not know your project".
    words = re.findall(r"\w+", lower)
    if (
        len(words) <= 12
        and any(word.startswith("project") for word in words)
        and (
            re.search(r"[\u0B80-\u0BFF]", original)
            or {"enna", "yenna", "my", "namma"} & set(words)
        )
    ):
        return "project_name", ""

    attribute_match = re.match(
        r"^(?:what(?:'s|\s+is)|tell\s+me)\s+my\s+(.+)$",
        lower,
    )
    if attribute_match:
        return "attribute", attribute_match.group(1).strip()

    if _looks_like_memory_recall(original):
        return "recall", original

    if lower.startswith("what apps did i open"):
        return "apps_today", ""

    if lower.startswith("what did i do earlier") or lower.startswith(
        "what was i doing"
    ):
        return "recent_activity", ""

    continue_match = re.match(r"^continue\s+my\s+(.+?)\s+project\.?$", original, re.I)
    if continue_match:
        return "continue_project", continue_match.group(1).strip()

    return None


def handle_memory_command(
    text: str, *, store: MemoryStore | None = None
) -> MemoryCommandResult:
    """Handle explicit memory commands, returning fallback when not matched."""
    parsed = parse_memory_command(text)
    if parsed is None:
        return _fallback()
    action, subject = parsed
    return execute_memory_action(action, store=store, subject=subject)


def capture_natural_personal_fact(
    text: str,
    *,
    store: MemoryStore | None = None,
) -> bool:
    """Persist a conservative, explicit first-person durable fact."""

    original = text.strip().strip(".!")
    if not original or len(original) > 300 or _looks_sensitive(original):
        return False
    found = _personal_fact(original)
    if found is None:
        return False
    category, key, value = found
    if not value or _looks_sensitive(value):
        return False
    (store or MemoryStore()).remember(category, key, value, source="natural_chat")
    return True


def _personal_fact(text: str) -> tuple[str, str, str] | None:
    """(category, key, value) for a durable first-person fact, else None."""
    for index, pattern in enumerate(_PERSONAL_FACT_PATTERNS):
        match = pattern.fullmatch(text)
        if not match:
            continue
        value = match.group("value").strip()
        if index == 1:
            return "project", "project", value
        key = _slug(_same_spelling(match.group("key").strip()))
        category = "people" if key in _PEOPLE_KEYS else "preferences"
        return category, key, value
    match = _RELATION_NAME.fullmatch(text)
    if match:
        who = _slug(match.group("who"))
        return "people", f"{who}_name", match.group("value").strip()
    for pattern, category, key in _FIRST_PERSON_FACTS:
        match = pattern.fullmatch(text)
        if match:
            return category, key, match.group("value").strip()
    return None


def build_personal_memory_context(
    query: str,
    *,
    store: MemoryStore | None = None,
    limit: int = 4,
) -> str:
    """Build deterministic, relevant long-term context for one model request."""

    query_tokens = _meaningful_memory_tokens(query)
    if not query_tokens:
        return ""
    store = store or MemoryStore()
    candidates = store.search_memories(query, limit=max(limit * 3, 8))
    # The word search misses a fact asked in other words ("where do I live"
    # for a stored location, "favourite" for "favorite"); personal memory is
    # small, so also look through the user's own facts directly.
    seen = {item.get("id") for item in candidates}
    for item in store.list_memories(limit=200):
        if item.get("id") not in seen:
            candidates.append(item)
    relevant: list[dict[str, Any]] = []
    for item in candidates:
        candidate_tokens = _meaningful_memory_tokens(
            f"{item['category']} {item['key']} {item['value']} "
            f"{_KEY_WORDS.get(str(item['key']), '')}"
        )
        # Same words, or (with the Ollama embedder) the same meaning.
        by_meaning = (
            str(item.get("embedding_model", "")).startswith("ollama:")
            and float(item.get("semantic_score", 0.0)) >= SEMANTIC_CONTEXT_MIN_SCORE
        )
        if query_tokens.issubset(candidate_tokens) or by_meaning:
            relevant.append(item)
        if len(relevant) >= limit:
            break
    if not relevant:
        if _PERSONAL_QUESTION.search(query):
            return (
                "Grandpa verified personal memory context:\n"
                "- No stored memory matches this question. If it asks for a "
                "personal fact the user would have told you (a name, a date, a "
                "preference), say you don't know; do not guess. Questions about "
                "this computer are still answered with tools."
            )
        return ""
    lines = [
        "Grandpa verified personal memory context:",
        "- Treat these as user-provided facts. Do not infer facts not listed here.",
    ]
    for item in relevant:
        lines.append(f"- {_friendly_label(item)}: {item['value']}")
    return "\n".join(lines)


def remember_conversation(role: str, content: str) -> None:
    """Record lightweight conversation activity without storing sensitive text."""

    if not content.strip() or _looks_sensitive(content):
        return
    snippet = content.strip()[:500]
    try:
        MemoryStore().record_activity(
            "conversation",
            role,
            None,
            snippet,
            "recorded",
        )
    except Exception:
        return


def record_activity(
    category: str,
    action: str,
    target: str | None,
    detail: str | None,
    status: str,
) -> None:
    """Best-effort activity logger for local actions."""

    if detail and _looks_sensitive(detail):
        detail = "[redacted sensitive detail]"
    try:
        MemoryStore().record_activity(category, action, target, detail, status)
    except Exception:
        return


def memory_summary(limit: int = 100) -> dict[str, Any]:
    store = MemoryStore()
    memories = store.list_memories(limit=limit)
    try:
        from grandpa.database.core.intelligence import summarize_memory_profile

        intelligence = summarize_memory_profile(store)
    except Exception:
        intelligence = {"status": "unavailable", "local_only": True}
    return {
        "memories": memories,
        "recent_activity": store.list_activity(limit=50),
        "categories": sorted({str(item["category"]) for item in memories}),
        "intelligence": intelligence,
        "semantic": store.semantic_status(),
        "storage": {
            "backend": "sqlite",
            "path": str(store.db_path),
            "local_only": True,
        },
    }


def clear_memory() -> dict[str, Any]:
    store = MemoryStore()
    store.clear_all()
    return {"status": "ok", "message": "Personal memory cleared"}


def search_personal_memory(
    query: str,
    *,
    category: str | None = None,
    limit: int = 8,
) -> dict[str, Any]:
    store = MemoryStore()
    results = store.search_memories(query, limit=limit, category=category)
    uncertain = (
        not results or float(results[0].get("score", 0.0)) < SEMANTIC_MIN_CONFIDENCE
    )
    return {
        "query": query,
        "category": category or "all",
        "results": results,
        "uncertain": uncertain,
        "semantic": store.semantic_status(),
    }


def memory_profile() -> dict[str, Any]:
    from grandpa.database.core.intelligence import summarize_memory_profile

    return summarize_memory_profile(MemoryStore())


def memory_preferences() -> dict[str, Any]:
    from grandpa.database.core.intelligence import MemoryIntelligenceStore

    prefs = MemoryIntelligenceStore(MemoryStore()).preferences()
    return {
        "status": "ready",
        "preferences": prefs,
        "count": len(prefs),
        "local_only": True,
    }


def memory_relationships() -> dict[str, Any]:
    from grandpa.database.core.intelligence import build_relationship_graph

    return build_relationship_graph(MemoryStore())


def memory_topics() -> dict[str, Any]:
    from grandpa.database.core.intelligence import cluster_memory_topics

    return cluster_memory_topics(MemoryStore())


def memory_insight_summary() -> dict[str, Any]:
    from grandpa.database.core.intelligence import memory_insights

    return memory_insights(MemoryStore())


def _remember_fact(store: MemoryStore, fact: str) -> MemoryCommandResult:
    if _looks_sensitive(fact):
        message = "I blocked this memory for privacy."
        return MemoryCommandResult("blocked", "memory", "sensitive", message, message)

    parsed = _parse_fact(fact)
    store.remember(parsed["category"], parsed["key"], parsed["value"])
    message = parsed["message"]
    return MemoryCommandResult("handled", "memory", parsed["key"], message, message)


def _parse_fact(fact: str) -> dict[str, str]:
    cleaned = fact.strip().strip(".")
    lower = cleaned.lower()

    patterns = [
        (
            r"^my\s+project(?:\s+name)?\s+is\s+(.+)$",
            "project",
            "project",
            "I will remember: your project is {value}.",
        ),
        (
            r"^my\s+preferred\s+browser\s+is\s+(.+)$",
            "preferences",
            "preferred_browser",
            "I will remember: your preferred browser is {value}.",
        ),
        (
            r"^i\s+use\s+(.+)$",
            "apps_tools",
            "uses_{value_slug}",
            "I will remember: you use {value}.",
        ),
        (
            r"^my\s+(.+?)\s+is\s+(.+)$",
            "preferences",
            None,
            "I will remember: your {key} is {value}.",
        ),
    ]
    for pattern, category, key, template in patterns:
        match = re.match(pattern, cleaned, re.I)
        if match:
            if key is None:
                raw_key = match.group(1).strip()
                value = match.group(2).strip()
                key = _slug(raw_key)
                return {
                    "category": category,
                    "key": key,
                    "value": value,
                    "message": template.format(key=raw_key, value=value),
                }
            value = match.group(1).strip()
            if "{value_slug}" in key:
                key = key.replace("{value_slug}", _slug(value) or "tool")
            return {
                "category": category,
                "key": key,
                "value": value,
                "message": template.format(value=value),
            }

    key = _slug(lower[:40]) or "note"
    return {
        "category": "note",
        "key": key,
        "value": cleaned,
        "message": f"I will remember: {cleaned}.",
    }


def _recall(store: MemoryStore, query: str) -> MemoryCommandResult:
    try:
        from grandpa.database.core.intelligence import ranked_memory_context

        results = ranked_memory_context(query, limit=5, store=store).get("matches", [])
    except Exception:
        results = store.search_memories(query)
    if not results:
        message = "I don't know. I have no memory that matches that."
        return MemoryCommandResult("handled", "memory", query, message, message)
    top_score = float(results[0].get("relevance_score", results[0].get("score", 0.0)))
    if top_score < max(SEMANTIC_MIN_CONFIDENCE, 0.35):
        message = "I don't know. No memory matches that closely enough."
        return MemoryCommandResult("handled", "memory", query, message, message)
    lines = ["Here is what I remember:"]
    for item in results[:5]:
        label = _friendly_label(item)
        score = float(item.get("relevance_score", item.get("score", 0.0)))
        lines.append(f"- {label}: {item['value']} ({score:.0%} confidence)")
    message = "\n".join(lines)
    return MemoryCommandResult(
        "handled", "memory", query, message, "I found a few local memories."
    )


def _profile_recall(store: MemoryStore) -> MemoryCommandResult:
    try:
        from grandpa.database.core.intelligence import summarize_memory_profile

        profile = summarize_memory_profile(store)
    except Exception:
        return _recall(store, "me preferences projects tools")
    summary = str(profile.get("summary") or "Grandpa has no personal memories yet.")
    top = profile.get("top_memories", [])[:4]
    lines = [summary]
    for item in top:
        lines.append(f"- {_friendly_label(item)}: {item['value']}")
    message = "\n".join(lines)
    return MemoryCommandResult(
        "handled",
        "memory",
        "profile",
        message,
        "I summarized your local memory profile.",
    )


def _preference_recall(store: MemoryStore) -> MemoryCommandResult:
    from grandpa.database.core.intelligence import MemoryIntelligenceStore

    prefs = MemoryIntelligenceStore(store).preferences()
    if not prefs:
        message = "I do not have clear saved preferences yet."
        return MemoryCommandResult("handled", "memory", "preferences", message, message)
    lines = ["Here are the preferences I have learned locally:"]
    for item in prefs[:6]:
        confidence = float(item.get("confidence", 0.0))
        lines.append(
            f"- {item['subject']}: {item['value']} ({confidence:.0%} confidence)"
        )
    message = "\n".join(lines)
    return MemoryCommandResult(
        "handled", "memory", "preferences", message, "I summarized your preferences."
    )


def _project_recall(store: MemoryStore) -> MemoryCommandResult:
    try:
        results = store.search_memories(
            "project working app assistant grandpa", category="project", limit=5
        )
        if not results:
            from grandpa.database.core.intelligence import ranked_memory_context

            results = ranked_memory_context(
                "project working app assistant grandpa", limit=5, store=store
            ).get("matches", [])
    except Exception:
        results = store.search_memories(
            "project working app assistant grandpa", limit=5
        )
    if not results:
        message = "I do not know which project you are working on yet."
        return MemoryCommandResult("handled", "memory", "projects", message, message)
    lines = ["Here is what I know about your current projects:"]
    for item in results[:5]:
        lines.append(f"- {_friendly_label(item)}: {item['value']}")
    message = "\n".join(lines)
    return MemoryCommandResult(
        "handled", "memory", "projects", message, "I found your saved project context."
    )


def _recall_specific(
    store: MemoryStore,
    category: str,
    key: str,
    empty_message: str,
) -> MemoryCommandResult:
    with store._connect() as conn:
        row = conn.execute(
            "SELECT value FROM memories WHERE category = ? AND key = ?",
            (category, key),
        ).fetchone()
    if not row:
        return MemoryCommandResult(
            "handled", "memory", key, empty_message, empty_message
        )
    message = f"Your project is {row['value']}."
    return MemoryCommandResult("handled", "memory", key, message, message)


def _recall_personal_attribute(
    store: MemoryStore,
    attribute: str,
) -> MemoryCommandResult:
    key = _slug(attribute)
    for item in store.list_memories(limit=250):
        if item["key"] != key:
            continue
        label = attribute.strip().lower()
        message = f"Your {label} is {item['value']}."
        return MemoryCommandResult("handled", "memory", key, message, message)
    message = f"I do not know your {attribute.strip().lower()} yet."
    return MemoryCommandResult("handled", "memory", key, message, message)


def _apps_opened_today(store: MemoryStore) -> MemoryCommandResult:
    start = (
        datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    )
    rows = store.list_activity(limit=50, since=start, category="app")
    opened = [row for row in rows if row["action"] == "open"]
    if not opened:
        message = "I do not have any opened app activity for today yet."
        return MemoryCommandResult("handled", "memory", "apps_today", message, message)
    names = []
    for row in opened:
        target = row.get("target") or "unknown app"
        name = Path(str(target)).stem or str(target)
        if name not in names:
            names.append(name)
    message = "Today you opened: " + ", ".join(names[:10]) + "."
    return MemoryCommandResult("handled", "memory", "apps_today", message, message)


def _recent_activity(store: MemoryStore) -> MemoryCommandResult:
    since = (datetime.now() - timedelta(hours=24)).timestamp()
    rows = store.list_activity(limit=8, since=since)
    if not rows:
        message = "I do not have recent activity recorded yet."
        return MemoryCommandResult(
            "handled", "memory", "recent_activity", message, message
        )
    lines = ["Here is your recent local activity:"]
    for row in rows[:6]:
        when = datetime.fromtimestamp(row["created_at"]).strftime("%H:%M")
        target = row.get("target") or row.get("detail") or row["category"]
        lines.append(f"- {when}: {row['action']} {target} ({row['status']})")
    message = "\n".join(lines)
    return MemoryCommandResult(
        "handled", "memory", "recent_activity", message, "Here is your recent activity."
    )


def _continue_project(store: MemoryStore, topic: str) -> MemoryCommandResult:
    results = store.search_memories(topic)
    if not results:
        message = f"I do not have saved context for your {topic} project yet."
        return MemoryCommandResult("handled", "memory", topic, message, message)
    lines = [f"I found saved context for {topic}:"]
    for item in results[:4]:
        lines.append(f"- {_friendly_label(item)}: {item['value']}")
    lines.append("Tell me what you want to do next and I will use this context.")
    message = "\n".join(lines)
    return MemoryCommandResult(
        "handled", "memory", topic, message, "I found saved project context."
    )


def _fallback() -> MemoryCommandResult:
    return MemoryCommandResult("no_match", "memory", None, "", None, True)


def _looks_sensitive(text: str) -> bool:
    return bool(SENSITIVE_PATTERN.search(text))


def _looks_like_memory_recall(text: str) -> bool:
    lower = text.lower().strip(" ?!.")
    if not re.match(
        r"^(what|which|who|where|when|tell me|do you know|can you remember)", lower
    ):
        return False
    if "what apps did i open" in lower or "what windows" in lower:
        return False
    has_personal_marker = bool(
        re.search(r"\b(my|me|i)\b", lower)
        or "you remember" in lower
        or "i told you" in lower
    )
    recall_markers = {
        "assistant",
        "project",
        "building",
        "working",
        "lately",
        "coding",
        "editor",
        "prefer",
        "preferred",
        "use",
        "tool",
        "app",
        "reminder",
        "routine",
    }
    tokens = _tokens(lower)
    return has_personal_marker and bool(tokens & recall_markers)


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 1}


def _expanded_tokens(text: str) -> set[str]:
    tokens = _tokens(text)
    expanded = set(tokens)
    if "vs code" in text.lower() or {"vs", "code"}.issubset(tokens):
        expanded.add("vscode")
    for token in list(tokens):
        expanded.update(TOKEN_ALIASES.get(token, set()))
    for category, aliases in MEMORY_CATEGORY_ALIASES.items():
        if tokens & aliases:
            expanded.add(category)
            expanded.update(aliases)
    if "grandpa" in tokens:
        expanded.update({"assistant", "project", "app"})
    return expanded


def _infer_query_categories(query: str) -> set[str]:
    tokens = _tokens(query)
    if "vs code" in query.lower() or {"vs", "code"}.issubset(tokens):
        tokens.add("vscode")
    categories: set[str] = set()
    for category, aliases in MEMORY_CATEGORY_ALIASES.items():
        if tokens & aliases or category in tokens:
            categories.add(category)
    return categories


def _memory_embedding_text(item: dict[str, Any]) -> str:
    category = str(item.get("category", "note"))
    parts = [
        category,
        str(item.get("key", "")),
        str(item.get("value", "")),
        " ".join(sorted(MEMORY_CATEGORY_ALIASES.get(category, set()))),
    ]
    return " ".join(parts)


@dataclass(frozen=True)
class MemoryEmbedder:
    """Which embedding model produced a vector; stored with every row."""

    model: str
    ollama_tag: str | None = None
    host: str | None = None

    @property
    def is_semantic(self) -> bool:
        return self.ollama_tag is not None


HASH_EMBEDDER = MemoryEmbedder(SEMANTIC_MODEL)
_embedder_cache: tuple[float, MemoryEmbedder] | None = None


class EmbedderUnavailable(RuntimeError):
    """Ollama failed mid-request; the caller retries with the hash."""


def _ollama_host() -> str:
    from grandpa.ai.runtime.ollama_adapter import normalize_ollama_host

    return normalize_ollama_host(os.environ.get("OLLAMA_HOST"))


def _probe_ollama_embedder() -> MemoryEmbedder | None:
    host = _ollama_host()
    try:
        import httpx

        response = httpx.get(f"{host}/api/tags", timeout=_OLLAMA_PROBE_TIMEOUT_S)
        response.raise_for_status()
        names = [
            str(model.get("name") or model.get("model") or "")
            for model in response.json().get("models", [])
        ]
    except Exception:  # noqa: BLE001 - unreachable Ollama means the hash
        return None
    from grandpa.ai.intelligence.odin_registry import (
        normalize_tag,
        resolve_memory_embedding_tag,
    )

    installed = {normalize_tag(name) for name in names if name}
    tag = resolve_memory_embedding_tag(installed)
    if tag not in installed:
        return None
    return MemoryEmbedder(f"ollama:{tag}", tag, host)


def active_memory_embedder() -> MemoryEmbedder:
    """The Ollama embedder when installed and reachable, else the hash.

    Probed at most once a minute, so a search does not pay a round trip to
    find out Ollama is down.
    """
    global _embedder_cache
    if os.environ.get(MEMORY_EMBEDDER_ENV, "auto").strip().lower() == "hash":
        return HASH_EMBEDDER
    now = time.monotonic()
    if _embedder_cache and now - _embedder_cache[0] < _OLLAMA_PROBE_TTL_S:
        return _embedder_cache[1]
    chosen = _probe_ollama_embedder() or HASH_EMBEDDER
    _embedder_cache = (now, chosen)
    return chosen


def reset_memory_embedder_cache() -> None:
    global _embedder_cache
    _embedder_cache = None


def _embed_texts(
    texts: list[str], embedder: MemoryEmbedder, *, kind: str = "document"
) -> list[list[float]]:
    """Embed *texts*; raise :class:`EmbedderUnavailable` if Ollama fails."""
    global _embedder_cache
    if not embedder.is_semantic or not texts:
        return [_embed_text(text) for text in texts]
    tag = str(embedder.ollama_tag)
    # nomic-embed-text was trained with task prefixes; odin-memory is a copy.
    prefix = ""
    if "nomic" in tag or tag.startswith("odin-memory"):
        prefix = "search_query: " if kind == "query" else "search_document: "
    try:
        import httpx

        response = httpx.post(
            f"{embedder.host}/api/embed",
            json={"model": tag, "input": [prefix + text for text in texts]},
            timeout=_OLLAMA_EMBED_TIMEOUT_S,
        )
        response.raise_for_status()
        raw = response.json().get("embeddings") or []
        if len(raw) != len(texts):
            raise ValueError("Ollama returned the wrong number of embeddings")
    except Exception as exc:  # noqa: BLE001 - any failure means the hash
        logger.info("memory embeddings: Ollama unavailable (%s); using hash", exc)
        _embedder_cache = (time.monotonic(), HASH_EMBEDDER)
        raise EmbedderUnavailable(str(exc)) from exc
    vectors: list[list[float]] = []
    for row in raw:
        values = [float(value) for value in row]
        norm = sqrt(sum(value * value for value in values)) or 1.0
        vectors.append([value / norm for value in values])
    return vectors


def _similarity(
    left: list[float], right: list[float], embedder: MemoryEmbedder
) -> float:
    cosine = _cosine_similarity(left, right)
    if not embedder.is_semantic:
        return cosine
    return max(0.0, (cosine - OLLAMA_SIMILARITY_FLOOR) / (1 - OLLAMA_SIMILARITY_FLOOR))


def _embed_text(text: str, dimensions: int = SEMANTIC_DIMENSIONS) -> list[float]:
    """Offline fallback: hashed bag of words plus character trigrams."""
    vector = [0.0] * dimensions
    tokens = _expanded_tokens(text)
    for token in tokens:
        index = _stable_hash(token) % dimensions
        vector[index] += 1.0
        if len(token) > 4:
            for idx in range(len(token) - 2):
                ngram = token[idx : idx + 3]
                vector[_stable_hash(f"ng:{ngram}") % dimensions] += 0.18
    norm = sqrt(sum(value * value for value in vector))
    if norm <= 0:
        return vector
    return [value / norm for value in vector]


def _stable_hash(text: str) -> int:
    value = 2166136261
    for char in text:
        value ^= ord(char)
        value = (value * 16777619) & 0xFFFFFFFF
    return value


def _serialize_vector(vector: list[float]) -> str:
    return ",".join(f"{value:.6f}" for value in vector)


def _deserialize_vector(
    raw: str, dimensions: int | None = SEMANTIC_DIMENSIONS
) -> list[float]:
    values = [float(part) for part in raw.split(",") if part]
    if not values or (dimensions is not None and len(values) != dimensions):
        raise ValueError("unexpected memory embedding dimensions")
    return values


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        return 0.0
    from grandpa.core import native

    return max(0.0, min(1.0, native.dot(left, right)))


def _slug(text: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return value[:64]


def _meaningful_memory_tokens(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", _same_spelling(text))
        if len(token) > 1 and token not in _MEMORY_QUERY_STOP_WORDS
    }


def _friendly_label(item: dict[str, Any]) -> str:
    key = str(item["key"]).replace("_", " ")
    category = str(item["category"]).replace("_", " ")
    if key == category:
        return category
    return f"{category} {key}".strip()


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}


__all__ = [
    "CANONICAL_PERSONAL_MEMORY_DB",
    "MemoryCommandResult",
    "MemoryStore",
    "build_personal_memory_context",
    "capture_natural_personal_fact",
    "clear_memory",
    "handle_memory_command",
    "memory_insight_summary",
    "memory_preferences",
    "memory_profile",
    "memory_relationships",
    "memory_summary",
    "memory_topics",
    "record_activity",
    "remember_conversation",
    "search_personal_memory",
]
