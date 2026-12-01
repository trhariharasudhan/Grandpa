"""Actions waiting for the user's yes, kept in SQLite.

Something Grandpa proposes on its own (a coding change, a scheduled send) is
queued here. The user approves or denies it (``/v1/approvals``, the desktop
app); a queued item expires after a while if nobody answers.

The table layout is kept stable so approvals queued by earlier versions are
still readable.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_DENIED = "denied"
STATUS_EXPIRED = "expired"
STATUS_EXECUTED = "executed"

TIER_TRIVIAL = "trivial"
TIER_LOW = "low"
TIER_MEDIUM = "medium"
TIER_HIGH = "high"

_COLUMNS = (
    "id",
    "action_type",
    "description",
    "payload",
    "permission_key",
    "tier",
    "status",
    "created_at",
    "expires_at",
    "notification_sent",
    "decision_at",
)
_SELECT = f"SELECT {', '.join(_COLUMNS)} FROM pending_actions"


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class PendingAction:
    id: str
    action_type: str
    description: str
    payload: dict[str, Any]
    permission_key: str
    tier: str
    status: str = STATUS_PENDING
    created_at: str = ""
    expires_at: str = ""
    notification_sent: bool = False
    decision_at: str | None = None

    @classmethod
    def from_row(cls, row: tuple) -> PendingAction:
        values = dict(zip(_COLUMNS, row))
        values["payload"] = json.loads(values["payload"] or "{}")
        values["notification_sent"] = bool(values["notification_sent"])
        values["created_at"] = values["created_at"] or ""
        values["expires_at"] = values["expires_at"] or ""
        return cls(**values)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "action_type": self.action_type,
            "description": self.description,
            "payload": json.dumps(self.payload),
            "permission_key": self.permission_key,
            "tier": self.tier,
            "status": self.status,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "notification_sent": int(self.notification_sent),
            "decision_at": self.decision_at,
        }


class ApprovalStore:
    def __init__(self, db_path: str | Path = "") -> None:
        path = Path(db_path) if db_path else Path.home() / ".grandpa" / "approvals.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            """CREATE TABLE IF NOT EXISTS pending_actions (
                id TEXT PRIMARY KEY,
                action_type TEXT NOT NULL,
                description TEXT NOT NULL,
                payload TEXT NOT NULL,
                permission_key TEXT NOT NULL,
                tier TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                notification_sent INTEGER NOT NULL DEFAULT 0,
                decision_at TEXT
            )"""
        )
        self._conn.commit()

    def queue_action(
        self,
        action_type: str,
        description: str,
        payload: dict[str, Any],
        permission_key: str,
        tier: str,
        ttl_hours: int = 24,
    ) -> PendingAction:
        now = _now()
        action = PendingAction(
            id=uuid.uuid4().hex[:12],
            action_type=action_type,
            description=description,
            payload=dict(payload),
            permission_key=permission_key,
            tier=tier,
            created_at=now.isoformat(),
            expires_at=(now + timedelta(hours=ttl_hours)).isoformat(),
        )
        row = action.to_dict()
        self._conn.execute(
            f"INSERT OR REPLACE INTO pending_actions ({', '.join(_COLUMNS)}) "
            f"VALUES ({', '.join('?' for _ in _COLUMNS)})",
            tuple(row[c] for c in _COLUMNS),
        )
        self._conn.commit()
        return action

    def _rows(self, where: str, args: tuple) -> list[PendingAction]:
        rows = self._conn.execute(f"{_SELECT} {where}", args).fetchall()
        return [PendingAction.from_row(r) for r in rows]

    def get_action(self, action_id: str) -> PendingAction | None:
        found = self._rows("WHERE id = ?", (action_id,))
        return found[0] if found else None

    def list_pending(self) -> list[PendingAction]:
        """Pending and not yet expired, oldest first."""
        return self._rows(
            "WHERE status = ? AND expires_at > ? ORDER BY created_at",
            (STATUS_PENDING, _now().isoformat()),
        )

    def list_approved(self) -> list[PendingAction]:
        return self._rows("WHERE status = ? ORDER BY created_at", (STATUS_APPROVED,))

    def update_status(
        self, action_id: str, status: str, *, notification_sent: bool | None = None
    ) -> None:
        sets, args = ["status = ?", "decision_at = ?"], [status, _now().isoformat()]
        if notification_sent is not None:
            sets.append("notification_sent = ?")
            args.append(int(notification_sent))
        self._conn.execute(
            f"UPDATE pending_actions SET {', '.join(sets)} WHERE id = ?",
            (*args, action_id),
        )
        self._conn.commit()

    def expire_stale(self) -> int:
        """Mark pending items past their time as expired; returns how many."""
        cur = self._conn.execute(
            "UPDATE pending_actions SET status = ? WHERE status = ? AND expires_at <= ?",
            (STATUS_EXPIRED, STATUS_PENDING, _now().isoformat()),
        )
        self._conn.commit()
        return cur.rowcount

    def close(self) -> None:
        self._conn.close()


__all__ = [
    "STATUS_APPROVED",
    "STATUS_DENIED",
    "STATUS_EXECUTED",
    "STATUS_EXPIRED",
    "STATUS_PENDING",
    "TIER_HIGH",
    "TIER_LOW",
    "TIER_MEDIUM",
    "TIER_TRIVIAL",
    "ApprovalStore",
    "PendingAction",
]
