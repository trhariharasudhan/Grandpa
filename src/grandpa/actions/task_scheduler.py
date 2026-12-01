"""Local routines and reminders for Grandpa.

This module keeps Phase 9 intentionally local-first and conservative. It stores
routines/reminders in SQLite, executes routine steps through the existing local
action safety pipeline, and never runs arbitrary shell commands.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from grandpa.platform.core.config import DEFAULT_CONFIG_DIR

#: Kept because ``doctor`` and a test import it. Not used as a default any
#: more: see :func:`default_scheduler_db`.
DEFAULT_SCHEDULER_DB = DEFAULT_CONFIG_DIR / "scheduler.db"


def default_scheduler_db() -> Path:
    """Where the scheduler database lives, resolved now rather than at import.

    A module-level default computed from ``DEFAULT_CONFIG_DIR`` is evaluated
    before anything has had a chance to set ``GRANDPA_HOME``, and when it is
    also a default argument it is bound a second time at definition. The result
    is one shared database per process regardless of the environment, which is
    how rows written by one test became visible to another.
    """
    from grandpa.platform.runtime_paths import grandpa_home

    return grandpa_home() / "scheduler.db"
SAFE_ROUTINE_ACTIONS = {
    "open chrome",
    "open edge",
    "open vs code",
    "open vscode",
    "open visual studio code",
    "open youtube",
    "open downloads folder",
    "open downloads",
    "open notepad",
    "open calculator",
    "open file explorer",
    "open control panel",
    "open settings",
    "open task manager",
}


@dataclass(frozen=True)
class SchedulerResult:
    status: str
    kind: str
    target: str | None
    message: str
    tts_text: str | None = None
    permission: str | None = "allowed"
    pending_action: dict[str, Any] | None = None
    should_fallback: bool = False


class SchedulerStore:
    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else default_scheduler_db()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS routines (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    name TEXT NOT NULL UNIQUE,
                    schedule TEXT,
                    actions_json TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    next_run_at REAL,
                    last_run_at REAL,
                    last_status TEXT,
                    last_message TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    text TEXT NOT NULL,
                    schedule TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    next_run_at REAL,
                    last_triggered_at REAL,
                    last_status TEXT,
                    last_message TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scheduler_notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at REAL NOT NULL,
                    kind TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    source_id INTEGER,
                    read_at REAL
                )
                """
            )
            _ensure_columns(
                conn,
                "routines",
                {
                    "last_run_at": "REAL",
                    "last_status": "TEXT",
                    "last_message": "TEXT",
                },
            )
            _ensure_columns(
                conn,
                "reminders",
                {
                    "last_triggered_at": "REAL",
                    "last_status": "TEXT",
                    "last_message": "TEXT",
                },
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_routines_next_run "
                "ON routines(enabled, next_run_at)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_reminders_next_run "
                "ON reminders(enabled, next_run_at)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_scheduler_notifications_created "
                "ON scheduler_notifications(created_at DESC)"
            )

    def upsert_routine(
        self,
        name: str,
        actions: list[str],
        *,
        schedule: str | None = None,
        enabled: bool = True,
    ) -> dict[str, Any]:
        now = time.time()
        next_run_at = _next_run_timestamp(schedule) if schedule and enabled else None
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO routines(
                    created_at, updated_at, name, schedule, actions_json, enabled, next_run_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    updated_at = excluded.updated_at,
                    schedule = excluded.schedule,
                    actions_json = excluded.actions_json,
                    enabled = excluded.enabled,
                    next_run_at = excluded.next_run_at
                """,
                (
                    now,
                    now,
                    name,
                    schedule,
                    json.dumps(actions),
                    1 if enabled else 0,
                    next_run_at,
                ),
            )
        return self.get_routine(name) or {}

    def get_routine(self, name: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, created_at, updated_at, name, schedule, actions_json, enabled,
                       next_run_at, last_run_at, last_status, last_message
                FROM routines
                WHERE lower(name) = lower(?)
                """,
                (name,),
            ).fetchone()
        return _routine_row(row) if row else None

    def list_routines(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, updated_at, name, schedule, actions_json, enabled,
                       next_run_at, last_run_at, last_status, last_message
                FROM routines
                ORDER BY enabled DESC, name ASC
                """
            ).fetchall()
        return [_routine_row(row) for row in rows]

    def set_routine_enabled(self, name: str, enabled: bool) -> dict[str, Any] | None:
        routine = self.get_routine(name)
        if not routine:
            return None
        next_run_at = (
            _next_run_timestamp(routine["schedule"])
            if enabled and routine["schedule"]
            else None
        )
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE routines
                SET enabled = ?, updated_at = ?, next_run_at = ?
                WHERE id = ?
                """,
                (1 if enabled else 0, time.time(), next_run_at, routine["id"]),
            )
        return self.get_routine(name)

    def delete_routine(self, name: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM routines WHERE lower(name) = lower(?)", (name,)
            )
        return cur.rowcount > 0

    def add_reminder(self, text: str, schedule: str) -> dict[str, Any]:
        now = time.time()
        next_run_at = _next_run_timestamp(schedule)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO reminders(created_at, updated_at, text, schedule, enabled, next_run_at)
                VALUES (?, ?, ?, ?, 1, ?)
                """,
                (now, now, text, schedule, next_run_at),
            )
        return self.get_reminder(cur.lastrowid) or {}

    def get_reminder(self, reminder_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, created_at, updated_at, text, schedule, enabled,
                       next_run_at, last_triggered_at, last_status, last_message
                FROM reminders
                WHERE id = ?
                """,
                (reminder_id,),
            ).fetchone()
        return _reminder_row(row) if row else None

    def set_reminder_enabled(self, reminder_id: int, enabled: bool) -> bool:
        """Turn a recurring reminder on or off. True if the row existed.

        The ``enabled`` column has been in this schema from the start and
        nothing ever wrote 0 to it, so a recurring reminder created by chat
        could be listed by ``grandpa reminders list`` and then cancelled by no
        command at all.
        """
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE reminders SET enabled = ?, updated_at = ? WHERE id = ?",
                (1 if enabled else 0, time.time(), int(reminder_id)),
            )
        return cur.rowcount > 0

    def delete_reminder(self, reminder_id: int) -> bool:
        """Remove a recurring reminder outright. True if the row existed."""
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM reminders WHERE id = ?", (int(reminder_id),)
            )
        return cur.rowcount > 0

    def list_reminders(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, updated_at, text, schedule, enabled,
                       next_run_at, last_triggered_at, last_status, last_message
                FROM reminders
                ORDER BY enabled DESC, next_run_at ASC, id DESC
                """
            ).fetchall()
        return [_reminder_row(row) for row in rows]

    def claim_due_routines(
        self, now: float | None = None, *, limit: int = 5
    ) -> list[dict[str, Any]]:
        now = time.time() if now is None else now
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, updated_at, name, schedule, actions_json, enabled,
                       next_run_at, last_run_at, last_status, last_message
                FROM routines
                WHERE enabled = 1 AND next_run_at IS NOT NULL AND next_run_at <= ?
                ORDER BY next_run_at ASC
                LIMIT ?
                """,
                (now, limit),
            ).fetchall()
            routines = [_routine_row(row) for row in rows]
            for routine in routines:
                conn.execute(
                    """
                    UPDATE routines
                    SET next_run_at = ?, last_run_at = ?, last_status = 'running',
                        last_message = 'Running', updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        _next_run_timestamp(
                            routine["schedule"], after=datetime.fromtimestamp(now)
                        ),
                        now,
                        now,
                        routine["id"],
                    ),
                )
        return routines

    def claim_due_reminders(
        self, now: float | None = None, *, limit: int = 10
    ) -> list[dict[str, Any]]:
        now = time.time() if now is None else now
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, updated_at, text, schedule, enabled,
                       next_run_at, last_triggered_at, last_status, last_message
                FROM reminders
                WHERE enabled = 1 AND next_run_at IS NOT NULL AND next_run_at <= ?
                ORDER BY next_run_at ASC
                LIMIT ?
                """,
                (now, limit),
            ).fetchall()
            reminders = [_reminder_row(row) for row in rows]
            for reminder in reminders:
                conn.execute(
                    """
                    UPDATE reminders
                    SET next_run_at = ?, last_triggered_at = ?, last_status = 'handled',
                        last_message = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        _next_run_timestamp(
                            reminder["schedule"], after=datetime.fromtimestamp(now)
                        ),
                        now,
                        f"Reminder: {reminder['text']}",
                        now,
                        reminder["id"],
                    ),
                )
        return reminders

    def complete_routine(self, routine_id: int, status: str, message: str) -> None:
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE routines
                SET last_status = ?, last_message = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, message[:2000], now, routine_id),
            )

    def add_notification(
        self,
        *,
        kind: str,
        title: str,
        message: str,
        source_id: int | None = None,
    ) -> dict[str, Any]:
        now = time.time()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO scheduler_notifications(created_at, kind, title, message, source_id, read_at)
                VALUES (?, ?, ?, ?, ?, NULL)
                """,
                (now, kind, title, message, source_id),
            )
        return {
            "id": cur.lastrowid,
            "created_at": now,
            "kind": kind,
            "title": title,
            "message": message,
            "source_id": source_id,
            "read_at": None,
        }

    def list_notifications(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, kind, title, message, source_id, read_at
                FROM scheduler_notifications
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [{key: row[key] for key in row.keys()} for row in rows]


SCHEDULER_ACTIONS: tuple[str, ...] = (
    "create_morning_routine",
    "set_morning_routine",
    "list_schedule",
    "disable_routine",
    "enable_routine",
    "run_routine",
    "create_recurring_reminder",
)
"""What handle_scheduler_command's regexes can decide to do.

``create_recurring_reminder`` writes to **scheduler.db**, while the one-shot
reminders in :mod:`grandpa.actions.reminders` live in **reminders.db**. Which store a
"remind me" phrase reaches is no longer a matter of which parser is tried
first: a phrase has to name a recurrence to be read as one here, and the
one-shot parser declines any phrase that names one. ``grandpa reminders list``
reads both stores, so the split is not something a user has to know about.

The audit found two defects here, both fixed: "remind me to X at 5pm" was read
as ``daily:17:00`` -- a standing appointment for someone who asked for one
reminder -- and a reminder created in chat was missing from the list. Nothing
was migrated between the stores; a recurring reminder has a schedule where a
one-shot has a due time, so there is nothing to migrate it to.
"""


def parse_scheduler_command(text: str) -> tuple[str, dict[str, object]] | None:
    """Decide which scheduler action a phrase asks for, or ``None``.

    Lifted from ``handle_scheduler_command`` unchanged, including the order the
    branches are tried in, which is what decides ambiguous phrases.
    """
    command = _normalise(text)
    if not command:
        return None

    if command in {"create a morning routine", "create morning routine"}:
        return "create_morning_routine", {}

    match = re.fullmatch(r"every morning open (.+)", command)
    if match:
        return "set_morning_routine", {"targets": match.group(1)}

    if command in {
        "what routines do i have",
        "list routines",
        "show routines",
        "what reminders do i have",
        "show reminders",
    }:
        return "list_schedule", {}

    match = re.fullmatch(r"(?:disable|turn off) (?:my )?(.+?)(?: routine)?", command)
    if match:
        return "disable_routine", {"name": match.group(1)}

    match = re.fullmatch(r"(?:enable|turn on) (?:my )?(.+?)(?: routine)?", command)
    if match:
        return "enable_routine", {"name": match.group(1)}

    match = re.fullmatch(r"(?:run|start) (?:my )?(.+?)(?: routine)?", command)
    if match:
        return "run_routine", {"name": match.group(1)}

    reminder = _parse_reminder(command)
    if reminder:
        return "create_recurring_reminder", dict(reminder)

    return None


def execute_scheduler_action(
    action: str,
    *,
    store: SchedulerStore | None = None,
    execute: bool = True,
    targets: str = "",
    name: str = "",
    text: str = "",
    schedule: str = "",
) -> SchedulerResult:
    """Perform one scheduler operation, already parsed. Bodies unchanged."""
    store = store or SchedulerStore()

    if action == "create_morning_routine":
        routine = store.upsert_routine(
            "morning routine",
            ["open chrome", "open vs code"],
            schedule="daily:09:00",
            enabled=True,
        )
        _record_scheduler_activity(
            "routine", "create", routine["name"], "daily:09:00", "handled"
        )
        return SchedulerResult(
            "handled",
            "scheduler",
            routine["name"],
            "Created morning routine: open Chrome and VS Code every day at 9:00 AM.",
            "Created your morning routine.",
        )

    if action == "set_morning_routine":
        actions = _actions_from_open_list(targets)
        if not actions:
            return _blocked(
                "I blocked this routine because it did not contain safe open actions."
            )
        routine = store.upsert_routine(
            "morning routine",
            actions,
            schedule="daily:09:00",
            enabled=True,
        )
        _record_scheduler_activity(
            "routine", "schedule", routine["name"], ", ".join(actions), "handled"
        )
        return SchedulerResult(
            "handled",
            "scheduler",
            routine["name"],
            f"Updated morning routine with {len(actions)} safe action(s).",
            "Updated your morning routine.",
        )

    if action == "list_schedule":
        return _list_schedule(store)

    if action in {"disable_routine", "enable_routine"}:
        enabled = action == "enable_routine"
        routine_name = _routine_name(name)
        routine = store.set_routine_enabled(routine_name, enabled)
        if not routine:
            return SchedulerResult(
                "handled",
                "scheduler",
                routine_name,
                f"I could not find a routine named {routine_name}.",
            )
        verb = "Enabled" if enabled else "Disabled"
        _record_scheduler_activity(
            "routine", "enable" if enabled else "disable", routine_name, None, "handled"
        )
        return SchedulerResult(
            "handled",
            "scheduler",
            routine_name,
            f"{verb} {routine_name}.",
            f"{verb} {routine_name}.",
        )

    if action == "run_routine":
        routine_name = _routine_name(name)
        routine = store.get_routine(routine_name)
        if not routine and routine_name == "work setup":
            routine = store.upsert_routine(
                "work setup", ["open chrome", "open vs code"], enabled=True
            )
        if not routine:
            return SchedulerResult(
                "handled",
                "scheduler",
                routine_name,
                f"I could not find a routine named {routine_name}.",
            )
        return _run_routine(routine, execute=execute)

    if action == "create_recurring_reminder":
        item = store.add_reminder(text, schedule)
        _record_scheduler_activity(
            "reminder", "create", item["text"], item["schedule"], "handled"
        )
        return SchedulerResult(
            "handled",
            "scheduler",
            str(item["id"]),
            f"Reminder set: {item['text']} ({_schedule_label(item['schedule'])}).",
            "Reminder set.",
        )

    return _fallback()


def handle_scheduler_command(
    text: str,
    *,
    store: SchedulerStore | None = None,
    execute: bool = True,
) -> SchedulerResult:
    parsed = parse_scheduler_command(text)
    if parsed is None:
        return _fallback()
    action, parameters = parsed
    return execute_scheduler_action(action, store=store, execute=execute, **parameters)


def scheduler_summary() -> dict[str, Any]:
    store = SchedulerStore()
    return {
        "routines": store.list_routines(),
        "reminders": store.list_reminders(),
        "notifications": store.list_notifications(limit=10),
        "storage": {
            "backend": "sqlite",
            "path": str(store.db_path),
            "local_only": True,
        },
    }


def run_routine(name: str) -> dict[str, Any]:
    store = SchedulerStore()
    routine = store.get_routine(_routine_name(name))
    if not routine:
        return {
            "status": "not_found",
            "message": f"I could not find a routine named {name}.",
        }
    result = _run_routine(routine, execute=True, automatic=False)
    return {
        "status": result.status,
        "message": result.message,
        "routine": routine,
    }


def set_routine_enabled(name: str, enabled: bool) -> dict[str, Any]:
    store = SchedulerStore()
    routine = store.set_routine_enabled(_routine_name(name), enabled)
    if not routine:
        return {
            "status": "not_found",
            "message": f"I could not find a routine named {name}.",
        }
    return {"status": "ok", "routine": routine}


def execute_due_once(
    store: SchedulerStore | None = None, *, now: float | None = None
) -> dict[str, Any]:
    store = store or SchedulerStore()
    due_time = time.time() if now is None else now
    reminders = store.claim_due_reminders(due_time)
    routines = store.claim_due_routines(due_time)
    events: list[dict[str, Any]] = []

    for reminder in reminders:
        message = f"Reminder: {reminder['text']}"
        notification = store.add_notification(
            kind="reminder",
            title="Grandpa Reminder",
            message=message,
            source_id=reminder["id"],
        )
        _record_scheduler_activity(
            "reminder", "trigger", reminder["text"], reminder["schedule"], "handled"
        )
        events.append(notification)

    for routine in routines:
        result = _run_routine(routine, execute=True, automatic=True)
        store.complete_routine(routine["id"], result.status, result.message)
        notification = store.add_notification(
            kind="routine",
            title=f"Routine: {routine['name']}",
            message=result.message,
            source_id=routine["id"],
        )
        events.append(notification)

    return {
        "status": "ok",
        "routines_run": len(routines),
        "reminders_triggered": len(reminders),
        "events": events,
    }


def _run_routine(
    routine: dict[str, Any], *, execute: bool, automatic: bool = False
) -> SchedulerResult:
    if not routine.get("enabled", True):
        return SchedulerResult(
            "handled",
            "scheduler",
            routine["name"],
            f"{routine['name']} is disabled. Enable it before running.",
        )
    lines = [f"Running {routine['name']}:"]
    statuses: list[str] = []
    for action in routine["actions"]:
        from grandpa.actions.local import handle_local_action

        result = handle_local_action(action, execute=execute)
        if automatic and result.status == "requires_confirmation":
            lines.append(f"- {action}: pending approval created")
            statuses.append(result.status)
            continue
        lines.append(f"- {action}: {result.message or result.status}")
        statuses.append(result.status)
    status = (
        "handled"
        if any(item == "handled" for item in statuses)
        else (
            "requires_confirmation"
            if any(item == "requires_confirmation" for item in statuses)
            else "unsupported"
        )
    )
    _record_scheduler_activity(
        "routine", "run", routine["name"], "; ".join(routine["actions"]), status
    )
    return SchedulerResult(
        status,
        "scheduler",
        routine["name"],
        "\n".join(lines),
        f"Ran {routine['name']}.",
    )


def _parse_reminder(command: str) -> dict[str, str] | None:
    match = re.fullmatch(r"remind me every minute to (.+)", command)
    if match:
        return {"text": match.group(1).strip(), "schedule": "minutely"}
    match = re.fullmatch(r"remind me to (.+) every minute", command)
    if match:
        return {"text": match.group(1).strip(), "schedule": "minutely"}
    match = re.fullmatch(r"remind me every hour to (.+)", command)
    if match:
        return {"text": match.group(1).strip(), "schedule": "hourly"}
    match = re.fullmatch(r"remind me to (.+) every hour", command)
    if match:
        return {"text": match.group(1).strip(), "schedule": "hourly"}
    # A daily reminder has to say so. This used to match "remind me to X at
    # 5pm" and return daily:17:00 -- a standing appointment for someone who
    # asked for one reminder. The one-shot parser claims that phrasing now, and
    # requiring the recurrence here as well means the two agree by rule rather
    # than by which one happens to be tried first.
    match = re.fullmatch(
        r"remind me to (.+?) (?:every day|daily) at "
        r"([0-9]{1,2})(?::([0-9]{2}))?\s*(am|pm)",
        command,
    ) or re.fullmatch(
        r"remind me (?:every day|daily) to (.+?) at "
        r"([0-9]{1,2})(?::([0-9]{2}))?\s*(am|pm)",
        command,
    )
    if match:
        hour = int(match.group(2))
        minute = int(match.group(3) or "0")
        suffix = match.group(4)
        if suffix == "pm" and hour != 12:
            hour += 12
        if suffix == "am" and hour == 12:
            hour = 0
        return {
            "text": match.group(1).strip(),
            "schedule": f"daily:{hour:02d}:{minute:02d}",
        }
    return None


def _list_schedule(store: SchedulerStore) -> SchedulerResult:
    routines = store.list_routines()
    reminders = store.list_reminders()
    if not routines and not reminders:
        return SchedulerResult(
            "handled",
            "scheduler",
            "schedule",
            "You do not have routines or reminders yet.",
        )
    lines = ["Your routines and reminders:"]
    if routines:
        lines.append("Routines:")
        for routine in routines:
            state = "enabled" if routine["enabled"] else "disabled"
            next_run = _time_label(routine.get("next_run_at"))
            lines.append(f"- {routine['name']} ({state}, next: {next_run})")
    if reminders:
        lines.append("Reminders:")
        for reminder in reminders:
            state = "enabled" if reminder["enabled"] else "disabled"
            lines.append(
                f"- {reminder['text']} ({state}, {_schedule_label(reminder['schedule'])})"
            )
    return SchedulerResult(
        "handled",
        "scheduler",
        "schedule",
        "\n".join(lines),
        "Here are your routines and reminders.",
    )


def _actions_from_open_list(raw: str) -> list[str]:
    parts = [part.strip() for part in re.split(r"\s+and\s+|,", raw) if part.strip()]
    actions = []
    for part in parts:
        action = part if part.startswith("open ") else f"open {part}"
        normalised = _normalise(action)
        if normalised in SAFE_ROUTINE_ACTIONS:
            actions.append(normalised)
    return actions


def _is_risky_routine_action(action: str) -> bool:
    return action.startswith(
        ("type ", "paste", "click ", "press ", "scroll ", "switch ")
    )


def _next_run_timestamp(
    schedule: str | None, *, after: datetime | None = None
) -> float | None:
    if not schedule:
        return None
    now = after or datetime.now()
    if schedule == "minutely":
        return (now + timedelta(minutes=1)).timestamp()
    if schedule == "hourly":
        return (now + timedelta(hours=1)).timestamp()
    match = re.fullmatch(r"daily:([0-9]{2}):([0-9]{2})", schedule)
    if match:
        candidate = now.replace(
            hour=int(match.group(1)),
            minute=int(match.group(2)),
            second=0,
            microsecond=0,
        )
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate.timestamp()
    match = re.fullmatch(r"weekly:([0-6]):([0-9]{2}):([0-9]{2})", schedule)
    if match:
        weekday = int(match.group(1))
        days_ahead = (weekday - now.weekday()) % 7
        candidate = now + timedelta(days=days_ahead)
        candidate = candidate.replace(
            hour=int(match.group(2)),
            minute=int(match.group(3)),
            second=0,
            microsecond=0,
        )
        if candidate <= now:
            candidate += timedelta(days=7)
        return candidate.timestamp()
    return None


def _routine_name(raw: str) -> str:
    name = raw.strip().lower()
    if not name.endswith("routine") and name not in {"work setup", "coding routine"}:
        name = f"{name} routine"
    if name == "coding routine routine":
        return "coding routine"
    return name


def _routine_row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "name": row["name"],
        "schedule": row["schedule"],
        "actions": json.loads(row["actions_json"] or "[]"),
        "enabled": bool(row["enabled"]),
        "next_run_at": row["next_run_at"],
        "next_run_label": _time_label(row["next_run_at"]),
        "last_run_at": row["last_run_at"],
        "last_run_label": _time_label(row["last_run_at"]),
        "last_status": row["last_status"],
        "last_message": row["last_message"],
    }


def _reminder_row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "text": row["text"],
        "schedule": row["schedule"],
        "schedule_label": _schedule_label(row["schedule"]),
        "enabled": bool(row["enabled"]),
        "next_run_at": row["next_run_at"],
        "next_run_label": _time_label(row["next_run_at"]),
        "last_triggered_at": row["last_triggered_at"],
        "last_triggered_label": _time_label(row["last_triggered_at"]),
        "last_status": row["last_status"],
        "last_message": row["last_message"],
    }


def _schedule_label(schedule: str | None) -> str:
    if not schedule:
        return "manual"
    if schedule == "minutely":
        return "every minute"
    if schedule == "hourly":
        return "every hour"
    match = re.fullmatch(r"daily:([0-9]{2}):([0-9]{2})", schedule)
    if match:
        return f"daily at {int(match.group(1)):02d}:{match.group(2)}"
    return schedule


def _time_label(timestamp: float | None) -> str:
    if not timestamp:
        return "manual"
    return (
        datetime.fromtimestamp(timestamp).strftime("%b %d, %I:%M %p").replace(" 0", " ")
    )


def _normalise(text: str) -> str:
    value = text.strip().lower()
    value = re.sub(r"[?!.\s]+$", "", value)
    return re.sub(r"\s+", " ", value)


def _record_scheduler_activity(
    category: str, action: str, target: str | None, detail: str | None, status: str
) -> None:
    try:
        from grandpa.memory.memory_context import record_activity

        record_activity(category, action, target, detail, status)
    except Exception:
        return


def _blocked(message: str) -> SchedulerResult:
    return SchedulerResult(
        "blocked", "scheduler", "routine", message, message, permission="blocked"
    )


def _ensure_columns(
    conn: sqlite3.Connection, table: str, columns: dict[str, str]
) -> None:
    existing = {
        row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    }
    for name, column_type in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {column_type}")


def _fallback() -> SchedulerResult:
    return SchedulerResult(
        "no_match", "scheduler", None, "", None, should_fallback=True
    )


__all__ = [
    "default_scheduler_db",
    "SchedulerResult",
    "SchedulerStore",
    "handle_scheduler_command",
    "execute_due_once",
    "run_routine",
    "scheduler_summary",
    "set_routine_enabled",
]
