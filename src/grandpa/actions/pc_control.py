"""Unified safe PC control layer for Grandpa.

The public entry points in this module separate action planning, risk
classification, approval, execution, and audit logging. Tests use dry-run and
mocked OS calls so dangerous operations never run during validation.
"""

from __future__ import annotations

import gzip
import json
import logging
import os
import secrets
import sqlite3
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import Any, Literal

from grandpa.platform.core.config import DEFAULT_CONFIG_DIR
from grandpa.platform.runtime_paths import runtime_dir

logger = logging.getLogger(__name__)

RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "BLOCKED"]
ActionStatus = Literal[
    "completed",
    "partial_success",
    "dry_run",
    "approval_required",
    "rejected",
    "blocked",
    "unsupported",
    "failed",
    "expired",
]


# Kept as names because they are exported and widely imported, but they are
# resolved through grandpa.platform.runtime_paths now: these used to be relative, so
# the audit log landed wherever the process was started from.
def audit_log_path() -> Path:
    """Where local actions are recorded, resolved when asked.

    ``RUNTIME_DIR`` and this were module-level constants, so they resolved
    GRANDPA_HOME once, at import, and anything importing grandpa before
    setting it wrote to the real home. ``runtime_dir()`` is already a
    function; call it instead of holding its answer.
    """
    return runtime_dir() / "logs" / "local_actions.jsonl"


PENDING_TTL_SECONDS = 300
DEFAULT_APPROVAL_DB = DEFAULT_CONFIG_DIR / "pc_control_approvals.db"
DEFAULT_RETENTION_CONFIG = DEFAULT_CONFIG_DIR / "pc_control_retention.json"
DEFAULT_RETENTION_DAYS = 30
DEFAULT_AUDIT_MAX_BYTES = 5 * 1024 * 1024
DEFAULT_AUDIT_KEEP_RECENT_LINES = 1000

_EMERGENCY_STOP_ACTIVE = False
_STORE_LOCK = threading.RLock()
_LAST_MAINTENANCE_SUMMARY: dict[str, Any] | None = None

LOW_RISK_ACTIONS = {
    "open_app",
    "open_folder",
    "detect_app",
    "list_windows",
    "volume_up",
    "volume_down",
    "volume_mute",
    "volume_unmute",
    "volume_set",
    "brightness_get",
    "brightness_set",
    "clipboard_read",
    "clipboard_write",
    "clipboard_clear",
    "clipboard_inspect",
    "clipboard_history",
    "list_monitors",
    "monitor_info",
    "active_process",
    "list_processes",
    "desktop_summary",
    "pc_diagnostics",
    "file_create",
    "browser_new_tab",
    "browser_context",
    "browser_tabs",
    "browser_summary",
    "browser_headings",
    "browser_links",
    "browser_buttons",
    "browser_diagnostics",
    "browser_task",
    "system_lock",
}
MEDIUM_RISK_ACTIONS = {
    "close_app",
    "focus_window",
    "minimize_window",
    "maximize_window",
    "restore_window",
    "close_window",
    "file_rename",
    "file_move",
    "file_copy",
    "keyboard_type",
    "keyboard_hotkey",
    "mouse_move",
    "mouse_click",
    "mouse_scroll",
    "mouse_drag",
    "desktop_navigate",
    "browser_open",
    "browser_search",
    "browser_back",
    "browser_forward",
}
HIGH_RISK_ACTIONS = {
    "file_delete",
    "system_sleep",
    "system_restart",
    "system_shutdown",
    "empty_recycle_bin",
}
BLOCKED_ACTIONS = {
    "file_permanent_delete",
    "script_run",
    "shell_run",
    "browser_submit_form",
    "browser_extract_password",
    "browser_purchase",
}

# Actions that always require explicit human approval, regardless of risk tier.
#
# Synthetic keyboard and mouse input is equivalent to arbitrary code execution:
# ``keyboard_hotkey`` opens a launcher and ``keyboard_type`` fills it in, which
# reaches exactly the capability ``script_run``/``shell_run`` are BLOCKED to
# prevent. Their blast radius is still classified MEDIUM (they are recoverable
# and scoped to the visible desktop), so rather than inflate the risk tier we
# gate them on approval directly.
#
# ``mouse_move`` and ``mouse_scroll`` are deliberately excluded — moving the
# cursor or scrolling cannot commit an action on its own.
APPROVAL_REQUIRED_ACTIONS = {
    # Closing ends a session the user may be relying on: not every
    # application asks about unsaved work on WM_CLOSE, and a console takes
    # its running process with it. close_app is close_window renamed.
    "close_app",
    "close_window",
    # Every synthetic-input action, which is the same set as
    # INLINE_CONSENT_ACTIONS below. The two disagreed: all seven were listed as
    # needing consent at the moment they run, while only four were declared to
    # need approval at all. That mattered because this set is not only read here
    # -- desktop/kernel/risk.py:requires_approval consults it *without* the
    # inline-consent check, so on the skill and kernel paths mouse_move,
    # mouse_scroll and desktop_navigate were gated by nothing. Here the
    # INLINE_CONSENT_ACTIONS branch runs first and blocks all seven, so this
    # addition changes no behaviour on this path; it makes the declaration true.
    "keyboard_type",
    "keyboard_hotkey",
    "mouse_click",
    "mouse_drag",
    "mouse_move",
    "mouse_scroll",
    "desktop_navigate",
    "browser_open",
    "browser_search",
    # Locking ends whatever the user is doing on screen: recoverable, so LOW
    # tier, but never unasked (V1-T6). Mirrored by the action catalogue's
    # _ALWAYS_CONFIRM.
    "system_lock",
}

INLINE_CONSENT_ACTIONS = {
    # Synthetic input: consent has to be given as it happens, so these are
    # refused here rather than staged for an approval code. The action layer
    # asks the caller and then calls the automation service directly.
    "keyboard_type",
    "keyboard_hotkey",
    "mouse_click",
    "mouse_drag",
    "mouse_move",
    "mouse_scroll",
    "desktop_navigate",
}

SAFE_APP_ALIASES = {
    "notepad": "notepad",
    "calculator": "calculator",
    "calc": "calculator",
    "chrome": "chrome",
    "firefox": "firefox",
    "mozilla firefox": "firefox",
    "edge": "edge",
    "vscode": "vscode",
    "vs code": "vscode",
    "visual studio code": "vscode",
    "code": "vscode",
    "paint": "paint",
    "mspaint": "paint",
    "file explorer": "explorer",
    "explorer": "explorer",
    "terminal": "terminal",
    "windows terminal": "terminal",
    "task manager": "task_manager",
    "control panel": "control_panel",
    "settings": "settings",
    "windows settings": "settings",
}
PROTECTED_WINDOWS_ROOT_NAMES = {
    "windows",
    "program files",
    "program files (x86)",
}
PROTECTED_PATH_PARTS = {
    "$recycle.bin",
    "system volume information",
}
PROTECTED_PATH_SEQUENCES = (
    (".ssh",),
    ("appdata", "local", "google", "chrome", "user data"),
    ("appdata", "local", "microsoft", "edge", "user data"),
    ("appdata", "local", "bravesoftware", "brave-browser", "user data"),
    ("appdata", "roaming", "mozilla", "firefox", "profiles"),
)
SECRET_KEYS = {"content", "text", "value", "clipboard", "password", "secret", "token"}


DEFAULT_RETENTION_POLICY = {
    "approval_retention_days": DEFAULT_RETENTION_DAYS,
    "audit_max_bytes": DEFAULT_AUDIT_MAX_BYTES,
    "audit_keep_recent_lines": DEFAULT_AUDIT_KEEP_RECENT_LINES,
}


@dataclass(frozen=True)
class LocalActionRequest:
    action_type: str
    target: str = ""
    args: dict[str, Any] = field(default_factory=dict)
    require_approval: bool = False
    dry_run: bool = False


@dataclass(frozen=True)
class PendingLocalAction:
    action_id: str
    request: LocalActionRequest
    risk_level: RiskLevel
    created_at: float
    expires_at: float
    status: str = "pending"
    decision: str = "pending"
    decision_timestamp: float | None = None
    # Out-of-band approval code; never surfaced through the HTTP API.
    approval_token: str = ""


@dataclass
class LocalActionResponse:
    ok: bool
    action_id: str | None
    status: ActionStatus
    message: str
    approval_required: bool
    risk_level: RiskLevel
    evidence: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "action_id": self.action_id,
            "status": self.status,
            "message": self.message,
            "approval_required": self.approval_required,
            "risk_level": self.risk_level,
            "evidence": self.evidence,
            "error": self.error,
        }


def run_local_action(
    payload: dict[str, Any] | LocalActionRequest,
) -> LocalActionResponse:
    from grandpa.actions.desktop.kernel.requests import coerce_request
    from grandpa.actions.desktop.kernel.risk import classify

    request = coerce_request(payload)
    risk = classify(request)
    return _run_local_action_impl(request, risk=risk)


def _run_local_action_impl(
    payload: dict[str, Any] | LocalActionRequest,
    *,
    risk: RiskLevel | None = None,
) -> LocalActionResponse:
    request = _coerce_request(payload)
    risk = risk or classify_risk(request)
    if risk == "BLOCKED":
        response = LocalActionResponse(
            ok=False,
            action_id=None,
            status="blocked",
            message="I blocked this action for safety.",
            approval_required=False,
            risk_level=risk,
            error="blocked_by_policy",
        )
        _audit(request, response, approval_status="blocked")
        return response

    guard = _preflight_guard(request, risk)
    if guard is not None:
        _audit(
            request,
            guard,
            approval_status="blocked" if guard.status == "blocked" else "none",
        )
        return guard

    if request.dry_run:
        response = LocalActionResponse(
            ok=True,
            action_id=None,
            status="dry_run",
            message=_dry_run_message(request, risk),
            approval_required=False,
            risk_level=risk,
            evidence={
                "would_execute": True,
                "action_type": request.action_type,
                "target": request.target,
            },
        )
        _audit(request, response, approval_status="dry_run")
        return response

    if _normalise_action_type(request.action_type) in INLINE_CONSENT_ACTIONS:
        # Keys and mouse are not stageable. A code is consent given up to
        # PENDING_TTL_SECONDS earlier, and a keystroke lands on whatever holds
        # focus when it is sent, not when it was approved -- so this door does
        # not offer one. Synthetic input goes through the action layer, which
        # asks the caller at the moment it acts.
        response = LocalActionResponse(
            ok=False,
            action_id=None,
            status="blocked",
            message=(
                "Typing, clicking and scrolling need a yes at the moment they "
                "run, so they cannot be approved with a code."
            ),
            approval_required=False,
            risk_level=risk,
            evidence={"inline_consent_required": True},
            error="inline_consent_required",
        )
        _audit(request, response, approval_status="blocked")
        return response

    if (
        request.require_approval
        or risk == "HIGH"
        or _normalise_action_type(request.action_type) in APPROVAL_REQUIRED_ACTIONS
    ):
        action_id = _create_pending(request)
        response = LocalActionResponse(
            ok=False,
            action_id=action_id,
            status="approval_required",
            message=_approval_message(request),
            approval_required=True,
            risk_level=risk,
            evidence={"pending": True, "expires_at": time.time() + PENDING_TTL_SECONDS},
        )
        _audit(request, response, approval_status="pending")
        return response

    if _EMERGENCY_STOP_ACTIVE and risk in {"MEDIUM", "HIGH"}:
        response = LocalActionResponse(
            ok=False,
            action_id=None,
            status="blocked",
            message="Emergency stop is active. Medium and high risk local actions are paused.",
            approval_required=False,
            risk_level=risk,
            error="emergency_stop_active",
        )
        _audit(request, response, approval_status="blocked")
        return response

    response = _execute(request, risk)
    _audit(request, response, approval_status="none")
    return response


def approve_local_action(action_id: str, token: str = "") -> LocalActionResponse:
    from grandpa.actions.desktop.kernel.approvals import approve

    return approve(action_id, token)


def _approve_local_action_impl(action_id: str, token: str = "") -> LocalActionResponse:
    with _STORE_LOCK:
        _expire_pending()
        pending = _load_pending_record(action_id)
        if pending is None:
            return _missing_or_decided_action(action_id)
        request = pending.request
        risk = classify_risk(request)
        if _consent_of(action_id) == DEFERRED:
            # Staged for a spoken yes from the origin that asked. A code is not
            # that yes, whoever holds it: this is the rule that stops an action
            # staged by voice being approved over HTTP or from the CLI.
            logger.warning(
                "Refused a code approval for deferred-consent action %s", action_id
            )
            return LocalActionResponse(
                ok=False,
                action_id=action_id,
                status="blocked",
                message=(
                    "That action is waiting for a yes from where it was asked, and "
                    "cannot be approved with a code."
                ),
                approval_required=True,
                risk_level=risk,
                error="wrong_origin",
            )
        # An action_id is not an authorisation. The approval code is delivered
        # out of band (operator console/log), so a caller that can only see the
        # HTTP response cannot approve what it staged. A wrong code is refused
        # without consuming the pending action, so a typo is recoverable.
        expected = pending.approval_token
        if not expected or not secrets.compare_digest(str(token or ""), expected):
            logger.warning(
                "Rejected approval for local action %s: invalid approval code",
                action_id,
            )
            response = LocalActionResponse(
                ok=False,
                action_id=action_id,
                status="blocked",
                message=(
                    "That approval code is not valid for this action. The code is "
                    "shown on the Grandpa console when the action is staged."
                ),
                approval_required=True,
                risk_level=risk,
                error="invalid_approval_token",
            )
            _audit(request, response, approval_status="invalid_token")
            return response
        if pending.expires_at <= time.time():
            _mark_pending_decision(action_id, status="expired", decision="expired")
            response = LocalActionResponse(
                ok=False,
                action_id=action_id,
                status="expired",
                message="That local action approval has expired and was not run.",
                approval_required=False,
                risk_level=risk,
                error="approval_expired",
            )
            _audit(request, response, approval_status="expired")
            return response
        if _EMERGENCY_STOP_ACTIVE and risk in {"MEDIUM", "HIGH"}:
            _mark_pending_decision(
                action_id, status="cancelled", decision="emergency_stop"
            )
            response = LocalActionResponse(
                ok=False,
                action_id=action_id,
                status="blocked",
                message="Emergency stop is active. This pending action was not run.",
                approval_required=False,
                risk_level=risk,
                error="emergency_stop_active",
            )
            _audit(request, response, approval_status="approved_blocked")
            return response
        _mark_pending_decision(action_id, status="approved", decision="approved")

    if _EMERGENCY_STOP_ACTIVE and risk in {"MEDIUM", "HIGH"}:
        response = LocalActionResponse(
            ok=False,
            action_id=action_id,
            status="blocked",
            message="Emergency stop is active. This pending action was not run.",
            approval_required=False,
            risk_level=risk,
            error="emergency_stop_active",
        )
        _audit(request, response, approval_status="approved_blocked")
        return response
    response = _execute(request, risk)
    response.action_id = action_id
    if response.ok:
        _set_approval_status(action_id, status="completed", decision="approved")
    else:
        _set_approval_status(action_id, status=response.status, decision="approved")
    _audit(request, response, approval_status="approved")
    return response


def reject_local_action(action_id: str) -> LocalActionResponse:
    from grandpa.actions.desktop.kernel.approvals import reject

    return reject(action_id)


def _reject_local_action_impl(action_id: str) -> LocalActionResponse:
    with _STORE_LOCK:
        _expire_pending()
        pending = _load_pending_record(action_id)
        if pending is None or _consent_of(action_id) == DEFERRED:
            # A deferred row is resolved only by the origin that staged it --
            # refusing it from here is as much a cross-origin decision as
            # approving it would be.
            return _missing_or_decided_action(action_id)
        request = pending.request
        _mark_pending_decision(action_id, status="rejected", decision="rejected")
    response = LocalActionResponse(
        ok=True,
        action_id=action_id,
        status="rejected",
        message="Rejected the pending local action.",
        approval_required=False,
        risk_level=classify_risk(request),
        evidence={"rejected": True},
    )
    _audit(request, response, approval_status="rejected")
    return response


def emergency_stop() -> LocalActionResponse:
    from grandpa.actions.desktop.kernel.emergency import activate

    return activate()


def _emergency_stop_impl() -> LocalActionResponse:
    global _EMERGENCY_STOP_ACTIVE
    _expire_pending()
    count = _mark_all_pending_cancelled()
    _EMERGENCY_STOP_ACTIVE = True
    request = LocalActionRequest("emergency_stop", "local_actions")
    response = LocalActionResponse(
        ok=True,
        action_id=None,
        status="completed",
        message=f"Emergency stop activated. Cancelled {count} pending local action(s).",
        approval_required=False,
        risk_level="HIGH",
        evidence={"cancelled_pending_actions": count},
    )
    _audit(request, response, approval_status="emergency_stop")
    return response


def reset_emergency_stop() -> None:
    from grandpa.actions.desktop.kernel.emergency import reset

    reset()


def _reset_emergency_stop_impl() -> None:
    global _EMERGENCY_STOP_ACTIVE
    _EMERGENCY_STOP_ACTIVE = False


def pending_action_count() -> int:
    from grandpa.actions.desktop.kernel.approvals import count_pending

    return count_pending()


def _pending_action_count_impl() -> int:
    _expire_pending()
    return len(list_pending_actions())


def initialize_pc_control_store() -> dict[str, Any]:
    return _initialize_pc_control_store_impl()


def _initialize_pc_control_store_impl() -> dict[str, Any]:
    return _run_pc_control_maintenance_impl()


def run_pc_control_maintenance() -> dict[str, Any]:
    from grandpa.actions.desktop.kernel.audits import cleanup

    return cleanup()


def _run_pc_control_maintenance_impl() -> dict[str, Any]:
    global _LAST_MAINTENANCE_SUMMARY
    started_at = time.time()
    summary: dict[str, Any] = {
        "started_at": started_at,
        "completed_at": None,
        "storage_healthy": False,
        "cleanup_completed": False,
        "errors": [],
        "expired_approvals": 0,
        "deleted_approval_records": 0,
        "audit_rotated": False,
        "audit_archived_path": None,
        "audit_kept_lines": 0,
        "retention": load_retention_policy(),
        "counts": {},
        "storage": {
            "backend": "sqlite",
            "path": str(get_approval_db_path()),
            "persistent": True,
            "local_only": True,
        },
    }
    with _STORE_LOCK:
        try:
            summary["expired_approvals"] = _expire_pending()
        except Exception as exc:
            summary["errors"].append(f"expire_pending:{exc.__class__.__name__}")
        try:
            summary["deleted_approval_records"] = _cleanup_old_approval_records(
                summary["retention"]
            )
        except Exception as exc:
            summary["errors"].append(f"approval_cleanup:{exc.__class__.__name__}")
        try:
            rotation = _rotate_audit_log_if_needed(summary["retention"])
            summary.update(rotation)
        except Exception as exc:
            summary["errors"].append(f"audit_rotation:{exc.__class__.__name__}")
        try:
            summary["counts"] = _approval_counts_by_status()
            summary["storage_healthy"] = _approval_db_is_healthy()
        except Exception as exc:
            summary["errors"].append(f"health:{exc.__class__.__name__}")
    summary["cleanup_completed"] = not summary["errors"]
    summary["completed_at"] = time.time()
    _LAST_MAINTENANCE_SUMMARY = summary
    return summary


def get_pc_control_runtime_health() -> dict[str, Any]:
    return _get_pc_control_runtime_health_impl()


def _get_pc_control_runtime_health_impl() -> dict[str, Any]:
    summary = _LAST_MAINTENANCE_SUMMARY or run_pc_control_maintenance()
    try:
        from grandpa.actions.desktop_context import pc_control_diagnostics

        diagnostics = pc_control_diagnostics()
    except Exception as exc:
        diagnostics = {"error": exc.__class__.__name__}
    try:
        from grandpa.actions.desktop.control import desktop_control_diagnostics

        services = desktop_control_diagnostics(platform=sys.platform)
    except Exception as exc:
        services = {"status": "failed", "error": exc.__class__.__name__, "services": []}
    return {
        "storage": summary.get("storage", {}),
        "retention": summary.get("retention", load_retention_policy()),
        "maintenance": summary,
        "counts": _approval_counts_by_status(),
        "diagnostics": diagnostics,
        "desktop_services": services,
    }


def list_pending_actions() -> list[dict[str, Any]]:
    from grandpa.actions.desktop.kernel.approvals import pending

    return pending()


def _list_pending_actions_impl() -> list[dict[str, Any]]:
    _expire_pending()
    return list_approval_records(statuses=("pending",))


def list_approval_records(
    *,
    statuses: tuple[str, ...] = (
        "pending",
        "approved",
        "completed",
        "rejected",
        "expired",
        "cancelled",
        "blocked",
        "failed",
    ),
    limit: int = 100,
) -> list[dict[str, Any]]:
    return _list_approval_records_impl(statuses=statuses, limit=limit)


def _list_approval_records_impl(
    *,
    statuses: tuple[str, ...] = (
        "pending",
        "approved",
        "completed",
        "rejected",
        "expired",
        "cancelled",
        "blocked",
        "failed",
    ),
    limit: int = 100,
) -> list[dict[str, Any]]:
    _expire_pending()
    safe_limit = max(1, min(int(limit or 100), 500))
    placeholders = ",".join("?" for _ in statuses)
    with _connect_approval_db() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM pc_control_approvals
            WHERE status IN ({placeholders})
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (*statuses, safe_limit),
        ).fetchall()
    return [_approval_row_to_dict(row) for row in rows]


def read_recent_audit_entries(limit: int = 100) -> list[dict[str, Any]]:
    from grandpa.actions.desktop.kernel.audits import recent

    return recent(limit)


def _read_recent_audit_entries_impl(limit: int = 100) -> list[dict[str, Any]]:
    path = get_audit_log_path()
    if not path.exists():
        return []
    safe_limit = max(1, min(int(limit or 100), 500))
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[
            -safe_limit:
        ]
    except OSError:
        return []
    entries: list[dict[str, Any]] = []
    for line in lines:
        try:
            raw = json.loads(line)
        except json.JSONDecodeError:
            continue
        action_type = str(raw.get("action_type", ""))
        entries.append(
            {
                "timestamp": float(raw.get("timestamp") or 0),
                "action_type": action_type,
                "target": _redact_target(action_type, str(raw.get("target", ""))),
                "risk_level": str(raw.get("risk_level", "LOW")),
                "status": str(raw.get("status", "")),
                "decision": str(raw.get("approval_status", raw.get("decision", ""))),
                "dry_run": bool(raw.get("dry_run", False)),
                "ok": bool(raw.get("ok", False)),
                "action_id": raw.get("action_id"),
            }
        )
    return entries


def classify_risk(request: LocalActionRequest) -> RiskLevel:
    from grandpa.actions.desktop.kernel.risk import classify

    return classify(request)  # type: ignore[return-value]


def _classify_risk_impl(request: LocalActionRequest) -> RiskLevel:
    action = _normalise_action_type(request.action_type)
    if action in BLOCKED_ACTIONS:
        return "BLOCKED"
    if action in HIGH_RISK_ACTIONS:
        return "HIGH"
    if action in MEDIUM_RISK_ACTIONS:
        return "MEDIUM"
    if action in LOW_RISK_ACTIONS:
        return "LOW"
    return "BLOCKED"


def _execute(request: LocalActionRequest, risk: RiskLevel) -> LocalActionResponse:
    try:
        action = _normalise_action_type(request.action_type)
        if action in {"open_app", "detect_app"}:
            return _execute_app(request, action)
        if action == "open_folder":
            return _execute_open_folder(request)
        if action == "close_app":
            return _execute_window_alias(request, "close")
        if action in {
            "list_windows",
            "focus_window",
            "minimize_window",
            "maximize_window",
            "restore_window",
            "close_window",
        }:
            return _execute_window(request, action)
        if action.startswith("volume_"):
            return _execute_volume(request, action)
        if action == "empty_recycle_bin":
            return _execute_empty_recycle_bin()
        if action.startswith("brightness_"):
            return _execute_brightness(request, action)
        if action.startswith("clipboard_"):
            return _execute_clipboard(request, action)
        if action in {"list_monitors", "monitor_info"}:
            return _execute_monitor(request, action)
        if action in {
            "active_process",
            "list_processes",
            "desktop_summary",
            "pc_diagnostics",
        }:
            return _execute_desktop_context(request, action)
        if action.startswith("file_"):
            return _execute_file(request, action)
        if action.startswith("keyboard_") or action.startswith("mouse_"):
            return _execute_input(request, action)
        if action.startswith("system_"):
            return _execute_system(request, action)
        if action.startswith("browser_"):
            return _execute_browser(request, action)
    except Exception as exc:
        return LocalActionResponse(
            ok=False,
            action_id=None,
            status="failed",
            message="I could not complete that local action.",
            approval_required=False,
            risk_level=risk,
            error=exc.__class__.__name__,
        )
    return LocalActionResponse(
        ok=False,
        action_id=None,
        status="blocked",
        message="I blocked this action for safety.",
        approval_required=False,
        risk_level="BLOCKED",
        error="unknown_action_type",
    )


def _execute_app(request: LocalActionRequest, action: str) -> LocalActionResponse:
    """Launch or focus an application, approval already settled.

    The service refuses to start a browser without consent -- the rule moved
    there so that every route obeys it, not just chat. pc_control carries the
    answer rather than re-deriving it: a caller that has already asked says so
    with ``args["confirmed"]``, and a caller that has not gets the refusal,
    which is the right default for the server API.
    """
    from grandpa.actions.desktop.control import get_application_service

    return get_application_service().execute(
        request, action, confirmed=bool(request.args.get("confirmed"))
    )


def _execute_open_folder(request: LocalActionRequest) -> LocalActionResponse:
    path = _resolve_path(request.target)
    if not path.exists() or not path.is_dir():
        return LocalActionResponse(
            False,
            None,
            "failed",
            f"I could not find the folder: {request.target}",
            False,
            "LOW",
            {"path": str(path)},
            error="missing_folder",
        )
    if _is_protected_path(path):
        return LocalActionResponse(
            False,
            None,
            "blocked",
            "I blocked this folder action because the path is protected.",
            False,
            "HIGH",
            {"path": str(path)},
            error="protected_path",
        )
    os.startfile(path)  # type: ignore[attr-defined]  # noqa: S606
    return LocalActionResponse(
        True,
        None,
        "completed",
        f"Opened folder: {path}",
        False,
        "LOW",
        {"path": str(path)},
    )


def _execute_window_alias(
    request: LocalActionRequest, action: str
) -> LocalActionResponse:
    from grandpa.actions.desktop.control import get_window_service

    return get_window_service().execute_alias(request, action)


def _execute_window(request: LocalActionRequest, action: str) -> LocalActionResponse:
    from grandpa.actions.desktop.control import get_window_service

    return get_window_service().execute(request, action)


def _execute_volume(request: LocalActionRequest, action: str) -> LocalActionResponse:
    from grandpa.actions.desktop.control import get_power_service

    return get_power_service().execute_volume(request, action, platform=sys.platform)


def _execute_empty_recycle_bin() -> LocalActionResponse:
    from grandpa.actions.desktop.control import get_power_service

    return get_power_service().execute_empty_recycle_bin(platform=sys.platform)


def _execute_brightness(
    request: LocalActionRequest, action: str
) -> LocalActionResponse:
    from grandpa.actions.desktop.control import get_power_service

    return get_power_service().execute_brightness(request, action)


def _execute_monitor(request: LocalActionRequest, action: str) -> LocalActionResponse:
    from grandpa.actions.desktop.control import get_monitor_service

    return get_monitor_service().execute(request, action)


def _execute_desktop_context(
    request: LocalActionRequest, action: str
) -> LocalActionResponse:
    from grandpa.actions.desktop.control import get_diagnostics_service

    return get_diagnostics_service().execute(request, action)


def _execute_clipboard(request: LocalActionRequest, action: str) -> LocalActionResponse:
    from grandpa.actions.desktop.control import get_clipboard_service

    return get_clipboard_service().execute(request, action)


def _execute_file(request: LocalActionRequest, action: str) -> LocalActionResponse:
    """Hand a file operation to the files domain, which owns them all.

    pc_control used to carry its own file service. There were two
    implementations of create/rename/move/copy/delete, with two protected-path
    lists that had each drifted past the other, and the action layer reached the
    second one directly -- around the preflight guard above, so file_delete ran
    with no path check at all. One owner removes the question of which guard
    applied.

    The translation is mechanical: a LocalActionRequest names the action in
    pc_control's vocabulary and carries its arguments in ``args``; a FileAction
    names it in the domain's. Approval has already been granted by the time this
    runs -- delete is in APPROVAL_REQUIRED_ACTIONS -- so consent is passed
    through rather than asked for a second time.
    """
    from grandpa.actions.files.executor import FileExecutor
    from grandpa.actions.files.models import FileAction

    args = dict(request.args)
    source = request.target
    destination = str(args.pop("destination", "") or "")

    if action == "file_create":
        kind = str(args.get("kind", "file"))
        domain_action = "create_folder" if kind == "folder" else "create_file"
    elif action == "file_rename":
        # pc_control has always accepted either a bare new name or a full
        # destination path here, and a full path crossed directories -- the old
        # service called Path.rename, which moves. The domain separates the two,
        # so the distinction is made here rather than changing what a caller of
        # pc_control can ask for.
        new_name = str(args.pop("new_name", "") or "")
        if destination and Path(destination).parent != Path("."):
            domain_action = "move"
        else:
            domain_action = "rename"
            destination = destination or new_name
    elif action == "file_read":
        domain_action = "read"
    else:
        domain_action = action.removeprefix("file_")

    result = FileExecutor().execute(
        FileAction(
            action=domain_action,
            source=source,
            destination=destination,
            args=args,
        ),
        confirm=lambda *_: True,
    )

    evidence: dict[str, Any] = {"path": str(result.path) if result.path else source}
    if result.destination:
        evidence["destination"] = str(result.destination)
    if result.contents is not None:
        evidence["content"] = result.contents
        evidence["size"] = len(result.contents.encode("utf-8"))

    ok = result.status == "handled"
    return LocalActionResponse(
        ok,
        None,
        "completed" if ok else ("blocked" if result.status == "blocked" else "failed"),
        result.message,
        False,
        _FILE_RISK.get(action, "MEDIUM"),
        evidence,
        error=None if ok else (result.error or result.status),
    )


_FILE_RISK = {
    "file_create": "LOW",
    "file_read": "LOW",
    "file_rename": "MEDIUM",
    "file_move": "MEDIUM",
    "file_copy": "MEDIUM",
    "file_delete": "HIGH",
}
"""pc_control's own tiers, unchanged by the move."""


def _execute_input(request: LocalActionRequest, action: str) -> LocalActionResponse:
    from grandpa.actions.desktop.control import get_automation_service

    return get_automation_service().execute(request, action, platform=sys.platform)


def _execute_system(request: LocalActionRequest, action: str) -> LocalActionResponse:
    from grandpa.actions.desktop.control import get_power_service

    return get_power_service().execute_system(action, platform=sys.platform)


_BROWSER_NAVIGATION = {
    "browser_open": "open_url",
    "browser_search": "search",
    "browser_new_tab": "new_tab",
    "browser_back": "back",
    "browser_forward": "forward",
}
"""Actions that move the window the user is looking at.

These go to ``grandpa.actions.browser``, the only place that knows the resolved address
and the ``tools.browser.trusted_domains`` list. They used to go to
``browser_control``, which called ``webbrowser.open`` straight away: chat asked
before navigating and this path did not, for the same action name. back and
forward were stubs there that never navigated at all; the domain sends a real
hotkey.
"""


def _execute_browser_navigation(
    request: LocalActionRequest, action: str
) -> LocalActionResponse:
    """Navigate through the browser domain, with approval already granted.

    browser_open and browser_search are in APPROVAL_REQUIRED_ACTIONS, so the
    operator has approved by the time this runs; consent is passed through
    rather than asked for a second time.
    """
    from grandpa.actions.browser.executor import BrowserExecutor
    from grandpa.actions.browser.models import BrowserAction
    from grandpa.actions.browser.safety import configured_trusted_domains

    name = _BROWSER_NAVIGATION[action]
    target = request.target or ""
    if name == "open_url":
        browser_action = BrowserAction(name, target=target, url=target)
    elif name == "search":
        browser_action = BrowserAction(name, provider="google", query=target)
    else:
        browser_action = BrowserAction(name)

    result = BrowserExecutor(
        confirmed=True, trusted_domains=configured_trusted_domains()
    ).execute(browser_action)
    ok = result.status == "handled"
    return LocalActionResponse(
        ok,
        None,
        "completed" if ok else ("blocked" if result.status == "blocked" else "failed"),
        result.message,
        False,
        "MEDIUM",
        {"url": result.url},
        error=None if ok else (result.error or result.status),
    )


def _execute_browser(request: LocalActionRequest, action: str) -> LocalActionResponse:
    from grandpa.actions.browser_control import execute_browser_action

    if action in _BROWSER_NAVIGATION:
        return _execute_browser_navigation(request, action)

    mapping = {
        "browser_context": ("context", "active"),
        "browser_tabs": ("tabs", "recent"),
        "browser_summary": ("summary", "visible"),
        "browser_headings": ("headings", "visible"),
        "browser_links": ("links", "visible"),
        "browser_buttons": ("buttons", "visible"),
        "browser_diagnostics": ("diagnostics", "browser"),
        "browser_task": ("task", request.target),
    }
    browser_action = mapping.get(action)
    if browser_action is None:
        return _blocked("I blocked this browser action for safety.")
    result = execute_browser_action(*browser_action)
    status: ActionStatus = {
        "handled": "completed",
        "requires_confirmation": "unsupported",
        "blocked": "blocked",
        "unsupported": "unsupported",
        "error": "failed",
    }.get(result.status, "failed")  # type: ignore[assignment]
    return LocalActionResponse(
        ok=status == "completed",
        action_id=None,
        status=status,
        message=result.message,
        approval_required=False,
        risk_level=(
            result.risk_level
            if result.risk_level in {"LOW", "MEDIUM", "HIGH", "BLOCKED"}
            else classify_risk(request)
        ),
        evidence={
            "browser": result.context.to_dict() if result.context else {},
            "details": _browser_result_details(result.target),
            "visible_only": True,
        },
        error=None if status == "completed" else result.status,
    )


def _preflight_guard(
    request: LocalActionRequest, risk: RiskLevel
) -> LocalActionResponse | None:
    action = _normalise_action_type(request.action_type)
    if action.startswith("file_"):
        paths = [request.target]
        if request.args.get("destination"):
            paths.append(str(request.args["destination"]))
        for raw in paths:
            path = _resolve_path(raw)
            if _is_protected_path(path):
                return LocalActionResponse(
                    ok=False,
                    action_id=None,
                    status="blocked",
                    message="I blocked this file operation because the path is protected.",
                    approval_required=False,
                    risk_level="HIGH",
                    evidence={"path": str(path)},
                    error="protected_path",
                )
    if action == "file_permanent_delete":
        return _blocked("Permanent delete is blocked by Grandpa's safety policy.")
    if action == "keyboard_hotkey":
        # Checked here, before the approval gate, so a denied shortcut fails
        # immediately instead of asking the operator to approve something that
        # can never run. The actuation layer re-checks as defence in depth.
        from grandpa.actions.desktop.control.automation import is_blocked_hotkey

        # Check both slots independently rather than resolving one. An empty
        # ``keys`` entry suppresses the fallback to ``target``, so checking only
        # the resolved value would let ``{"target": "win+r", "keys": ""}`` stage
        # for approval. Checking both can only ever block more, never less.
        if is_blocked_hotkey(request.args.get("keys")) or is_blocked_hotkey(
            request.target
        ):
            return _blocked(
                "I blocked this hotkey because it opens a command-execution surface."
            )
    if action in {"keyboard_type", "keyboard_hotkey", "mouse_click", "mouse_drag"}:
        try:
            from grandpa.actions.desktop_context import active_window_is_protected

            if active_window_is_protected():
                return LocalActionResponse(
                    ok=False,
                    action_id=None,
                    status="blocked",
                    message="I blocked this automation action because the active window appears sensitive.",
                    approval_required=False,
                    risk_level="HIGH",
                    evidence={"protected_window": True},
                    error="protected_window",
                )
        except Exception:
            pass
    return None


def _browser_result_details(target: str) -> dict[str, Any]:
    try:
        value = json.loads(target)
    except Exception:
        return {}
    return value if isinstance(value, dict) else {}


def _dry_run_message(request: LocalActionRequest, risk: RiskLevel) -> str:
    return f"Dry run: {request.action_type} would run on {request.target or 'the current target'} with {risk} risk."


def _approval_message(request: LocalActionRequest) -> str:
    return f"Approval required before running {request.action_type} on {request.target or 'this PC'}."


def get_approval_db_path() -> Path:
    return _get_approval_db_path_impl()


def _get_approval_db_path_impl() -> Path:
    configured = os.environ.get("GRANDPA_PC_CONTROL_DB")
    if configured:
        return Path(configured)
    return DEFAULT_APPROVAL_DB


def get_retention_config_path() -> Path:
    return _get_retention_config_path_impl()


def _get_retention_config_path_impl() -> Path:
    configured = os.environ.get("GRANDPA_PC_CONTROL_RETENTION_CONFIG")
    if configured:
        return Path(configured)
    return DEFAULT_RETENTION_CONFIG


def load_retention_policy() -> dict[str, int]:
    from grandpa.actions.desktop.kernel.audits import retention_policy

    return retention_policy()


def _load_retention_policy_impl() -> dict[str, int]:
    path = get_retention_config_path()
    policy = dict(DEFAULT_RETENTION_POLICY)
    try:
        if path.exists():
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                for key in policy:
                    value = loaded.get(key)
                    if isinstance(value, int) and value > 0:
                        policy[key] = value
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(policy, indent=2, sort_keys=True), encoding="utf-8"
            )
    except OSError:
        return policy
    except json.JSONDecodeError:
        return policy
    return policy


def _connect_approval_db() -> sqlite3.Connection:
    path = get_approval_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS pc_control_approvals (
            action_id TEXT PRIMARY KEY,
            action_type TEXT NOT NULL,
            target TEXT NOT NULL,
            args_json TEXT NOT NULL,
            risk_level TEXT NOT NULL,
            created_at REAL NOT NULL,
            expires_at REAL NOT NULL,
            status TEXT NOT NULL,
            approval_required INTEGER NOT NULL,
            decision TEXT NOT NULL,
            decision_timestamp REAL,
            approval_token TEXT NOT NULL DEFAULT ''
        )
        """
    )
    # Migrate approval databases created before out-of-band approval codes.
    columns = {
        str(row["name"])
        for row in conn.execute("PRAGMA table_info(pc_control_approvals)")
    }
    if "approval_token" not in columns:
        conn.execute(
            "ALTER TABLE pc_control_approvals "
            "ADD COLUMN approval_token TEXT NOT NULL DEFAULT ''"
        )
    # Deferred consent shares this store rather than keeping its own. Rows
    # staged before these columns existed were all pc_control token approvals,
    # which is what the defaults say.
    for column, declaration in (
        ("origin", "TEXT NOT NULL DEFAULT 'pc_control'"),
        ("consent", "TEXT NOT NULL DEFAULT 'token'"),
        ("payload_json", "TEXT NOT NULL DEFAULT '{}'"),
        # The focus witness, and the turn it was staged on. Columns of their own
        # rather than keys inside payload_json, because payload_json is
        # caller-supplied: a caller that could write its own witness or its own
        # turn number into the row could approve a keystroke against a screen
        # that was never checked. Empty witness and -1 turn mean "no witness
        # required", which is every row that existed before this and every
        # non-synthetic deferred row.
        ("witness_json", "TEXT NOT NULL DEFAULT ''"),
        ("staged_turn_seq", "INTEGER NOT NULL DEFAULT -1"),
        ("reask_count", "INTEGER NOT NULL DEFAULT 0"),
    ):
        if column not in columns:
            conn.execute(
                f"ALTER TABLE pc_control_approvals ADD COLUMN {column} {declaration}"
            )
    # The turn counter, in the same database as the approvals it governs. A
    # second store is what made audit finding 3 a dead end -- two pending stores
    # that could not resolve each other's requests -- so this is a table beside
    # the rows, not a file of its own.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS origin_turns (
            origin TEXT PRIMARY KEY,
            turn_seq INTEGER NOT NULL
        )
        """
    )
    return conn


# --- deferred consent ---------------------------------------------------------
#
# The same table, a second way in. pc_control's token approvals are for an
# operator who is not present: the code goes to the console, and anyone who can
# see the HTTP response still cannot approve. Deferred consent is for a caller
# who is present but cannot be asked mid-action -- voice, whose only question is
# the next thing the user says.
#
# Three rules, enforced here so no caller can forget them:
#   * a deferred row is approvable only by the origin that staged it, and never
#     with a token; a token row is never approvable by a deferred "yes"
#   * it expires on PENDING_TTL_SECONDS, the same policy as every other row
#   * one approval resolves one row. Staging a new deferred action supersedes
#     that origin's earlier one, so there is never a queue for a "yes" to drain

DEFERRED = "deferred"


def _current_turn_impl(origin: str) -> int:
    """This origin's turn counter. 0 before it has completed a turn."""
    if not origin:
        return 0
    with _connect_approval_db() as conn:
        row = conn.execute(
            "SELECT turn_seq FROM origin_turns WHERE origin = ?", (origin,)
        ).fetchone()
    return int(row["turn_seq"]) if row is not None else 0


def _bump_turn_impl(origin: str) -> int:
    """Record that ``origin`` finished a turn, and return the new count.

    Called once per completed turn. The expiry that matters for synthetic input
    is measured in turns, not seconds: a turn has no fixed duration, so a
    wall-clock window is either too short for a slow model call or too long to
    mean "the screen you were just looking at".
    """
    if not origin:
        return 0
    with _STORE_LOCK, _connect_approval_db() as conn:
        conn.execute(
            """
            INSERT INTO origin_turns (origin, turn_seq) VALUES (?, 1)
            ON CONFLICT(origin) DO UPDATE SET turn_seq = turn_seq + 1
            """,
            (origin,),
        )
        row = conn.execute(
            "SELECT turn_seq FROM origin_turns WHERE origin = ?", (origin,)
        ).fetchone()
    return int(row["turn_seq"]) if row is not None else 0


def _stage_deferred_impl(
    *,
    origin: str,
    action: str,
    target: str,
    parameters: dict[str, Any],
    payload: dict[str, Any],
    risk_level: str,
    witness: dict[str, Any] | None = None,
    reask_count: int = 0,
) -> dict[str, Any]:
    if not origin:
        raise ValueError("deferred consent needs an origin to bind the approval to")
    _expire_pending()
    now = time.time()
    action_id = uuid.uuid4().hex
    with _STORE_LOCK, _connect_approval_db() as conn:
        conn.execute(
            """
            UPDATE pc_control_approvals
            SET status = 'cancelled', decision = 'superseded', decision_timestamp = ?
            WHERE status = 'pending' AND consent = ? AND origin = ?
            """,
            (now, DEFERRED, origin),
        )
        conn.execute(
            """
            INSERT INTO pc_control_approvals (
                action_id, action_type, target, args_json, risk_level, created_at,
                expires_at, status, approval_required, decision, decision_timestamp,
                approval_token, origin, consent, payload_json,
                witness_json, staged_turn_seq, reask_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', 1, 'pending', NULL, '', ?, ?, ?,
                      ?, ?, ?)
            """,
            (
                action_id,
                action,
                target,
                json.dumps(parameters, ensure_ascii=True, sort_keys=True, default=str),
                risk_level,
                now,
                now + PENDING_TTL_SECONDS,
                origin,
                DEFERRED,
                json.dumps(payload, ensure_ascii=True, sort_keys=True, default=str),
                json.dumps(witness, ensure_ascii=True, sort_keys=True, default=str)
                if witness
                else "",
                _current_turn_impl(origin) if witness else -1,
                int(reask_count),
            ),
        )
    return {
        "id": action_id,
        "action": action,
        "origin": origin,
        "expires_at": now + PENDING_TTL_SECONDS,
        "witness": witness or None,
        "staged_turn_seq": _current_turn_impl(origin) if witness else -1,
        "reask_count": int(reask_count),
    }


def _peek_deferred_impl(
    *, origin: str, action_id: str | None = None
) -> dict[str, Any] | None:
    """Look at this origin's pending deferred row without resolving it.

    The witness has to be compared before the row is consumed: a mismatch
    re-stages against the new reading, and a claim that had already fired would
    leave nothing to re-ask about. Expiry is applied first, so a row past the TTL
    is simply not there -- that is the single wall-clock policy doing its job.
    """
    if not origin:
        return None
    _expire_pending()
    with _connect_approval_db() as conn:
        row = conn.execute(
            """
            SELECT * FROM pc_control_approvals
            WHERE status = 'pending' AND consent = ? AND origin = ?
              AND (? IS NULL OR action_id = ?)
            ORDER BY created_at DESC LIMIT 1
            """,
            (DEFERRED, origin, action_id, action_id),
        ).fetchone()
    if row is None or float(row["expires_at"]) <= time.time():
        return None
    witness_json = str(row["witness_json"] or "")
    return {
        "id": str(row["action_id"]),
        "action": str(row["action_type"]),
        "target": str(row["target"]),
        "origin": str(row["origin"]),
        "parameters": json.loads(row["args_json"] or "{}"),
        "payload": json.loads(row["payload_json"] or "{}"),
        "risk_level": str(row["risk_level"]),
        "witness": json.loads(witness_json) if witness_json else None,
        "staged_turn_seq": int(row["staged_turn_seq"]),
        "reask_count": int(row["reask_count"]),
    }


def _cancel_deferred_impl(*, origin: str, action_id: str, reason: str) -> bool:
    """Drop a pending deferred row without running it. Returns whether it moved."""
    if not origin or not action_id:
        return False
    with _STORE_LOCK, _connect_approval_db() as conn:
        moved = conn.execute(
            """
            UPDATE pc_control_approvals
            SET status = 'cancelled', decision = ?, decision_timestamp = ?
            WHERE action_id = ? AND origin = ? AND status = 'pending'
            """,
            (reason[:60] or "cancelled", time.time(), action_id, origin),
        ).rowcount
    return moved == 1


def _claim_deferred_impl(
    *, origin: str, decision: str = "approved", action_id: str | None = None
) -> dict[str, Any] | None:
    """Resolve this origin's one pending deferred row, or return None.

    ``action_id`` narrows the claim to that row; it never widens it. A row
    staged by another origin is not found, whatever id is given.

    The claim is the UPDATE ... WHERE status = 'pending', so two approvals racing
    for one row cannot both win.
    """
    if not origin:
        return None
    _expire_pending()
    with _STORE_LOCK, _connect_approval_db() as conn:
        row = conn.execute(
            """
            SELECT * FROM pc_control_approvals
            WHERE status = 'pending' AND consent = ? AND origin = ?
              AND (? IS NULL OR action_id = ?)
            ORDER BY created_at DESC LIMIT 1
            """,
            (DEFERRED, origin, action_id, action_id),
        ).fetchone()
        if row is None:
            return None
        if float(row["expires_at"]) <= time.time():
            return None
        claimed = conn.execute(
            """
            UPDATE pc_control_approvals
            SET status = ?, decision = ?, decision_timestamp = ?
            WHERE action_id = ? AND status = 'pending'
            """,
            (
                "approved" if decision == "approved" else "rejected",
                decision,
                time.time(),
                row["action_id"],
            ),
        ).rowcount
    if claimed != 1:
        return None
    witness_json = str(row["witness_json"] or "")
    return {
        "id": str(row["action_id"]),
        "action": str(row["action_type"]),
        "origin": str(row["origin"]),
        "parameters": json.loads(row["args_json"] or "{}"),
        "payload": json.loads(row["payload_json"] or "{}"),
        "witness": json.loads(witness_json) if witness_json else None,
        "staged_turn_seq": int(row["staged_turn_seq"]),
        "reask_count": int(row["reask_count"]),
    }


def _list_deferred_impl(origin: str) -> list[dict[str, Any]]:
    _expire_pending()
    with _connect_approval_db() as conn:
        rows = conn.execute(
            """
            SELECT action_id, action_type, target, origin, created_at, expires_at,
                   payload_json
            FROM pc_control_approvals
            WHERE status = 'pending' AND consent = ? AND origin = ?
            ORDER BY created_at DESC
            """,
            (DEFERRED, origin),
        ).fetchall()
    return [
        {
            "id": str(row["action_id"]),
            "action": str(row["action_type"]),
            "target": str(row["target"]),
            "origin": str(row["origin"]),
            "created_at": float(row["created_at"]),
            "expires_at": float(row["expires_at"]),
            "payload": json.loads(row["payload_json"] or "{}"),
        }
        for row in rows
    ]


def _consent_of(action_id: str) -> str:
    with _connect_approval_db() as conn:
        row = conn.execute(
            "SELECT consent FROM pc_control_approvals WHERE action_id = ?",
            (action_id,),
        ).fetchone()
    return str(row["consent"]) if row is not None else ""


def _approval_db_is_healthy() -> bool:
    with _connect_approval_db() as conn:
        result = conn.execute("PRAGMA quick_check").fetchone()
    return bool(result and result[0] == "ok")


def _approval_counts_by_status() -> dict[str, int]:
    with _connect_approval_db() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS count FROM pc_control_approvals GROUP BY status"
        ).fetchall()
    counts = {str(row["status"]): int(row["count"]) for row in rows}
    for status in (
        "pending",
        "completed",
        "approved",
        "rejected",
        "expired",
        "cancelled",
        "blocked",
        "failed",
    ):
        counts.setdefault(status, 0)
    return counts


def _request_from_row(row: sqlite3.Row) -> LocalActionRequest:
    try:
        args = json.loads(str(row["args_json"] or "{}"))
    except json.JSONDecodeError:
        args = {}
    if not isinstance(args, dict):
        args = {}
    return LocalActionRequest(
        action_type=str(row["action_type"]),
        target=str(row["target"] or ""),
        args=args,
        require_approval=bool(row["approval_required"]),
        dry_run=False,
    )


def _pending_from_row(row: sqlite3.Row) -> PendingLocalAction:
    return PendingLocalAction(
        action_id=str(row["action_id"]),
        request=_request_from_row(row),
        risk_level=str(row["risk_level"]),  # type: ignore[arg-type]
        created_at=float(row["created_at"]),
        expires_at=float(row["expires_at"]),
        status=str(row["status"]),
        decision=str(row["decision"]),
        decision_timestamp=float(row["decision_timestamp"])
        if row["decision_timestamp"] is not None
        else None,
        approval_token=str(
            row["approval_token"] if "approval_token" in row.keys() else ""
        ),
    )


def _approval_row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    action_type = str(row["action_type"])
    return {
        "id": str(row["action_id"]),
        "action_id": str(row["action_id"]),
        "action_type": action_type,
        "target": _redact_target(action_type, str(row["target"] or "")),
        "risk_level": str(row["risk_level"]),
        "status": str(row["status"]),
        "decision": str(row["decision"]),
        "created_at": float(row["created_at"]),
        "expires_at": float(row["expires_at"]),
        "decision_timestamp": float(row["decision_timestamp"])
        if row["decision_timestamp"] is not None
        else None,
        "approval_required": bool(row["approval_required"]),
        "dry_run": False,
    }


def _load_pending_record(action_id: str) -> PendingLocalAction | None:
    with _connect_approval_db() as conn:
        row = conn.execute(
            "SELECT * FROM pc_control_approvals WHERE action_id = ? AND status = 'pending'",
            (action_id,),
        ).fetchone()
    return _pending_from_row(row) if row is not None else None


def _load_approval_record(action_id: str) -> PendingLocalAction | None:
    with _connect_approval_db() as conn:
        row = conn.execute(
            "SELECT * FROM pc_control_approvals WHERE action_id = ?",
            (action_id,),
        ).fetchone()
    return _pending_from_row(row) if row is not None else None


def _mark_pending_decision(action_id: str, *, status: str, decision: str) -> bool:
    with _connect_approval_db() as conn:
        cur = conn.execute(
            """
            UPDATE pc_control_approvals
            SET status = ?, decision = ?, decision_timestamp = ?
            WHERE action_id = ? AND status = 'pending'
            """,
            (status, decision, time.time(), action_id),
        )
        return cur.rowcount == 1


def _set_approval_status(action_id: str, *, status: str, decision: str) -> None:
    with _connect_approval_db() as conn:
        conn.execute(
            """
            UPDATE pc_control_approvals
            SET status = ?, decision = ?, decision_timestamp = ?
            WHERE action_id = ?
            """,
            (status, decision, time.time(), action_id),
        )


def _mark_all_pending_cancelled() -> int:
    with _connect_approval_db() as conn:
        cur = conn.execute(
            """
            UPDATE pc_control_approvals
            SET status = 'cancelled', decision = 'emergency_stop', decision_timestamp = ?
            WHERE status = 'pending'
            """,
            (time.time(),),
        )
        return int(cur.rowcount)


def _missing_or_decided_action(action_id: str) -> LocalActionResponse:
    record = _load_approval_record(action_id)
    if record is None:
        return LocalActionResponse(
            ok=False,
            action_id=action_id,
            status="failed",
            message="No pending local action was found for that ID.",
            approval_required=False,
            risk_level="LOW",
            error="missing_pending_action",
        )
    status = "expired" if record.status == "expired" else "failed"
    return LocalActionResponse(
        ok=False,
        action_id=action_id,
        status=status,  # type: ignore[arg-type]
        message=f"That local action is already {record.status} and will not run again.",
        approval_required=False,
        risk_level=record.risk_level,
        error=f"already_{record.status}",
    )


def _create_pending(request: LocalActionRequest) -> str:
    _expire_pending()
    now = time.time()
    action_id = uuid.uuid4().hex
    risk = classify_risk(request)
    # Out-of-band approval code. The API caller that stages an action never
    # receives this; it is emitted only to the local operator's console/log, so
    # possession of an action_id alone cannot authorise execution.
    token = secrets.token_hex(4).upper()
    args_json = json.dumps(request.args, ensure_ascii=True, sort_keys=True, default=str)
    with _connect_approval_db() as conn:
        conn.execute(
            """
            INSERT INTO pc_control_approvals (
                action_id, action_type, target, args_json, risk_level, created_at,
                expires_at, status, approval_required, decision, decision_timestamp,
                approval_token
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, 'pending', NULL, ?)
            """,
            (
                action_id,
                request.action_type,
                request.target,
                args_json,
                risk,
                now,
                now + PENDING_TTL_SECONDS,
                int(
                    request.require_approval
                    or risk == "HIGH"
                    or _normalise_action_type(request.action_type)
                    in APPROVAL_REQUIRED_ACTIONS
                ),
                token,
            ),
        )
    logger.warning(
        "Local action %s requires approval: %s (risk %s). Approval code: %s "
        "(expires in %ds)",
        action_id,
        request.action_type,
        risk,
        token,
        PENDING_TTL_SECONDS,
    )
    return action_id


def _cleanup_old_approval_records(policy: dict[str, int]) -> int:
    retention_days = max(
        1, int(policy.get("approval_retention_days", DEFAULT_RETENTION_DAYS))
    )
    cutoff = time.time() - retention_days * 86400
    with _connect_approval_db() as conn:
        cur = conn.execute(
            """
            DELETE FROM pc_control_approvals
            WHERE status != 'pending'
              AND COALESCE(decision_timestamp, created_at) < ?
            """,
            (cutoff,),
        )
        return int(cur.rowcount)


def _rotate_audit_log_if_needed(policy: dict[str, int]) -> dict[str, Any]:
    path = get_audit_log_path()
    max_bytes = max(1, int(policy.get("audit_max_bytes", DEFAULT_AUDIT_MAX_BYTES)))
    keep_lines = max(
        1, int(policy.get("audit_keep_recent_lines", DEFAULT_AUDIT_KEEP_RECENT_LINES))
    )
    result = {
        "audit_rotated": False,
        "audit_archived_path": None,
        "audit_kept_lines": 0,
    }
    if not path.exists():
        return result
    try:
        if path.stat().st_size <= max_bytes:
            return result
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return result
    archive_lines = lines[:-keep_lines]
    keep = lines[-keep_lines:]
    timestamp = time.strftime("%Y%m%d-%H%M%S", time.localtime())
    archive_path = path.with_name(f"{path.name}.{timestamp}.gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    if archive_lines:
        with gzip.open(archive_path, "wt", encoding="utf-8") as fh:
            fh.write("\n".join(archive_lines) + "\n")
        result["audit_archived_path"] = str(archive_path)
    path.write_text(("\n".join(keep) + "\n") if keep else "", encoding="utf-8")
    result["audit_rotated"] = True
    result["audit_kept_lines"] = len(keep)
    return result


def _expire_pending() -> int:
    now = time.time()
    with _connect_approval_db() as conn:
        rows = conn.execute(
            "SELECT * FROM pc_control_approvals WHERE status = 'pending' AND expires_at <= ?",
            (now,),
        ).fetchall()
        conn.execute(
            """
            UPDATE pc_control_approvals
            SET status = 'expired', decision = 'expired', decision_timestamp = ?
            WHERE status = 'pending' AND expires_at <= ?
            """,
            (now, now),
        )
    for row in rows:
        request = _request_from_row(row)
        response = LocalActionResponse(
            ok=False,
            action_id=str(row["action_id"]),
            status="expired",
            message="That local action approval has expired and was not run.",
            approval_required=False,
            risk_level=str(row["risk_level"]),  # type: ignore[arg-type]
            error="approval_expired",
        )
        _audit(request, response, approval_status="expired")
    return len(rows)


def _audit(
    request: LocalActionRequest, response: LocalActionResponse, *, approval_status: str
) -> None:
    path = get_audit_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": time.time(),
        "action_type": request.action_type,
        "target": _redact_target(request.action_type, request.target),
        "risk_level": response.risk_level,
        "status": response.status,
        "dry_run": request.dry_run,
        "approval_status": approval_status,
        "ok": response.ok,
        "action_id": response.action_id,
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=True) + "\n")


def get_audit_log_path() -> Path:
    return _get_audit_log_path_impl()


def _get_audit_log_path_impl() -> Path:
    configured = os.environ.get("GRANDPA_LOCAL_ACTION_LOG")
    if configured:
        return Path(configured)
    base = runtime_dir()
    return base / "logs" / "local_actions.jsonl"


def _coerce_request(payload: dict[str, Any] | LocalActionRequest) -> LocalActionRequest:
    if isinstance(payload, LocalActionRequest):
        return payload
    return LocalActionRequest(
        action_type=_normalise_action_type(str(payload.get("action_type", ""))),
        target=str(payload.get("target", "") or ""),
        args=dict(payload.get("args") or {}),
        require_approval=bool(payload.get("require_approval", False)),
        dry_run=bool(payload.get("dry_run", False)),
    )


def _normalise_action_type(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _app_id(name: str) -> str | None:
    from grandpa.actions.desktop.control import get_application_service

    return get_application_service().app_id(name)


def _resolve_path(path: str) -> Path:
    from grandpa.actions.files.paths import resolve_path

    return resolve_path(path)


def _is_protected_path(path: Path) -> bool:
    parts = _normalised_path_parts(path)
    if _is_windows_root_protected(parts):
        return True
    if set(parts) & PROTECTED_PATH_PARTS:
        return True
    return any(
        _contains_path_sequence(parts, sequence)
        for sequence in PROTECTED_PATH_SEQUENCES
    )


def _normalised_path_parts(path: Path) -> tuple[str, ...]:
    resolved = path.expanduser().resolve(strict=False)
    raw = str(resolved).replace("/", "\\")
    if len(raw) >= 2 and raw[1] == ":":
        return tuple(
            part.rstrip("\\/").lower()
            for part in PureWindowsPath(raw).parts
            if part.rstrip("\\/")
        )
    return tuple(part.lower() for part in resolved.parts if part)


def _is_windows_root_protected(parts: tuple[str, ...]) -> bool:
    if len(parts) < 2:
        return False
    drive = parts[0]
    first_directory = parts[1]
    return drive.endswith(":") and first_directory in PROTECTED_WINDOWS_ROOT_NAMES


def _contains_path_sequence(parts: tuple[str, ...], sequence: tuple[str, ...]) -> bool:
    if len(sequence) > len(parts):
        return False
    return any(
        parts[index : index + len(sequence)] == sequence
        for index in range(len(parts) - len(sequence) + 1)
    )


def _redact_target(action_type: str, target: str) -> str:
    if _normalise_action_type(action_type).startswith("clipboard_"):
        return "[redacted]"
    if any(key in action_type.lower() for key in SECRET_KEYS):
        return "[redacted]"
    return target


def _blocked(message: str) -> LocalActionResponse:
    return LocalActionResponse(
        False, None, "blocked", message, False, "BLOCKED", error="blocked_by_policy"
    )


def _unsupported(message: str, risk: RiskLevel) -> LocalActionResponse:
    return LocalActionResponse(
        False, None, "unsupported", message, False, risk, error="unsupported"
    )


__all__ = [
    "audit_log_path",
    "LocalActionRequest",
    "LocalActionResponse",
    "approve_local_action",
    "classify_risk",
    "emergency_stop",
    "get_audit_log_path",
    "get_approval_db_path",
    "get_pc_control_runtime_health",
    "get_retention_config_path",
    "initialize_pc_control_store",
    "list_approval_records",
    "list_pending_actions",
    "load_retention_policy",
    "pending_action_count",
    "read_recent_audit_entries",
    "reject_local_action",
    "reset_emergency_stop",
    "run_pc_control_maintenance",
    "run_local_action",
]
