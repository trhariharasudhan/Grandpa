"""The Grandpa account (sign-in on the website's Supabase project).

The app signs in with email and password against Supabase Auth and reads
the user's own row of ``profiles`` (name and plan). Row level security on
Supabase means a signed-in user can only ever read their own row.

What is kept on this PC (``~/.grandpa/account.json``): the email, the plan
and the refresh token, so the app stays signed in. On Windows the token is
encrypted with DPAPI (only this Windows user can read it back). The
password is never stored. The project URL and the publishable key below
are public by design (the website ships them too); there is no secret here.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

SUPABASE_URL = os.environ.get(
    "GRANDPA_ACCOUNT_URL", "https://hprrwjmkusbxpyqjxxti.supabase.co"
)
PUBLISHABLE_KEY = os.environ.get(
    "GRANDPA_ACCOUNT_KEY", "sb_publishable_y8jlv2xu5IP3tX9hLqo6-A_NdCeBEI0"
)
# After the confirmation email, Supabase sends the user to the project's Site
# URL; with no sign-in on the website that is just the home page.
SITE = "https://trhariharasudhan.github.io/Grandpa/"
SIGN_UP_PAGE = SITE
PLANS = ("free", "pro", "max")
TIMEOUT = 15.0


def _store() -> Path:
    return Path.home() / ".grandpa" / "account.json"


# --- token protection ----------------------------------------------------------


def _protect(text: str) -> str:
    """Encrypt for this Windows user (DPAPI); elsewhere keep as base64."""
    raw = text.encode("utf-8")
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class Blob(ctypes.Structure):
                _fields_ = [
                    ("cbData", wintypes.DWORD),
                    ("pbData", ctypes.POINTER(ctypes.c_char)),
                ]

            src = Blob(
                len(raw),
                ctypes.cast(
                    ctypes.create_string_buffer(raw, len(raw)),
                    ctypes.POINTER(ctypes.c_char),
                ),
            )
            out = Blob()
            if ctypes.windll.crypt32.CryptProtectData(
                ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)
            ):
                data = ctypes.string_at(out.pbData, out.cbData)
                ctypes.windll.kernel32.LocalFree(out.pbData)
                return "dpapi:" + base64.b64encode(data).decode("ascii")
        except (OSError, AttributeError):
            log.warning("DPAPI unavailable; account token kept unencrypted")
    return "b64:" + base64.b64encode(raw).decode("ascii")


def _unprotect(blob: str) -> str:
    kind, _, body = str(blob).partition(":")
    data = base64.b64decode(body or "")
    if kind == "dpapi" and sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Blob(ctypes.Structure):
            _fields_ = [
                ("cbData", wintypes.DWORD),
                ("pbData", ctypes.POINTER(ctypes.c_char)),
            ]

        src = Blob(
            len(data),
            ctypes.cast(
                ctypes.create_string_buffer(data, len(data)),
                ctypes.POINTER(ctypes.c_char),
            ),
        )
        out = Blob()
        if not ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)
        ):
            raise OSError("could not decrypt the account token")
        text = ctypes.string_at(out.pbData, out.cbData)
        ctypes.windll.kernel32.LocalFree(out.pbData)
        return text.decode("utf-8")
    if kind == "b64":
        return data.decode("utf-8")
    raise OSError("unknown account token format")


# --- local state ---------------------------------------------------------------


def _read() -> dict[str, Any]:
    try:
        data = json.loads(_store().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(data: dict[str, Any]) -> None:
    path = _store()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def _public(data: dict[str, Any]) -> dict[str, Any]:
    """What the page may see: never the token."""
    if not data.get("email"):
        return {"signed_in": False, "plan": "free", "sign_up": SIGN_UP_PAGE}
    plan = data.get("plan") if data.get("plan") in PLANS else "free"
    return {
        "signed_in": True,
        "email": data.get("email", ""),
        "name": data.get("name", ""),
        "plan": plan,
        "checked": data.get("checked", 0),
        "sign_up": SIGN_UP_PAGE,
    }


def current_plan() -> str:
    """The plan last seen for this PC's account ("free" when signed out)."""
    return _public(_read())["plan"]


# --- Supabase calls --------------------------------------------------------------


def _client(http: Any = None) -> Any:
    if http is not None:
        return http
    import httpx

    return httpx.Client(timeout=TIMEOUT)


def _headers(token: str | None = None) -> dict[str, str]:
    h = {"apikey": PUBLISHABLE_KEY, "Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    return h


def _profile(http: Any, access: str, user_id: str) -> dict[str, Any]:
    r = http.get(
        f"{SUPABASE_URL}/rest/v1/profiles",
        params={"id": f"eq.{user_id}", "select": "email,full_name,plan"},
        headers=_headers(access),
    )
    if r.status_code != 200:
        return {}
    rows = r.json()
    return rows[0] if isinstance(rows, list) and rows else {}


def _save_session(http: Any, session: dict[str, Any]) -> dict[str, Any]:
    user = session.get("user") or {}
    row = _profile(http, session.get("access_token", ""), user.get("id", ""))
    data = {
        "email": row.get("email") or user.get("email", ""),
        "name": row.get("full_name", ""),
        "plan": row.get("plan", "free"),
        "token": _protect(session.get("refresh_token", "")),
        "checked": int(time.time()),
    }
    _write(data)
    return _public(data)


def _error(r: Any) -> str:
    try:
        body = r.json()
        msg = (
            body.get("error_description")
            or body.get("msg")
            or body.get("message")
            or ""
        )
    except ValueError:
        msg = ""
    if "invalid" in msg.lower() and "credential" in msg.lower():
        return "Wrong email or password."
    if "confirm" in msg.lower():
        return "Confirm your email first (check your inbox), then sign in."
    return msg or f"Sign-in failed ({r.status_code})."


def sign_in(email: Any, password: Any, http: Any = None) -> dict[str, Any]:
    email, password = str(email or "").strip(), str(password or "")
    if "@" not in email or not password:
        return {"ok": False, "error": "Enter your email and password."}
    try:
        with _client(http) as c:
            r = c.post(
                f"{SUPABASE_URL}/auth/v1/token",
                params={"grant_type": "password"},
                headers=_headers(),
                json={"email": email, "password": password},
            )
            if r.status_code != 200:
                return {"ok": False, "error": _error(r)}
            return {"ok": True, **_save_session(c, r.json())}
    except Exception as exc:  # network errors (httpx's are not OSError)
        log.info("account sign-in failed: %s", exc)
        return {
            "ok": False,
            "error": "Can't reach the Grandpa account service. Check the internet.",
        }


MIN_PASSWORD = 8


def sign_up(
    email: Any, password: Any, name: Any = "", http: Any = None
) -> dict[str, Any]:
    """Create a Grandpa account from the app (the website has no sign-in).

    With email confirmation on (Supabase default) the answer is ``confirm``:
    the user opens the email, then signs in here. Without it, the new session
    is kept and the user is signed in at once.
    """
    email, password = str(email or "").strip(), str(password or "")
    if "@" not in email or "." not in email.split("@")[-1]:
        return {"ok": False, "error": "Enter a valid email address."}
    if len(password) < MIN_PASSWORD:
        return {
            "ok": False,
            "error": f"Use a password of at least {MIN_PASSWORD} characters.",
        }
    body: dict[str, Any] = {"email": email, "password": password}
    if str(name or "").strip():
        body["data"] = {"full_name": str(name).strip()[:80]}
    try:
        with _client(http) as c:
            r = c.post(
                f"{SUPABASE_URL}/auth/v1/signup",
                params={"redirect_to": SITE},
                headers=_headers(),
                json=body,
            )
            if r.status_code not in (200, 201):
                message = _error(r)
                if "already" in message.lower() or "registered" in message.lower():
                    message = "That email already has an account. Sign in instead."
                return {"ok": False, "error": message}
            data = r.json()
            if data.get("access_token") and data.get("refresh_token"):
                return {"ok": True, **_save_session(c, data)}
            return {
                "ok": True,
                "confirm": True,
                "message": f"Check {email} for a confirmation email, then sign in here.",
                **_public({}),
            }
    except Exception as exc:  # noqa: BLE001 - network errors
        log.info("account sign-up failed: %s", exc)
        return {
            "ok": False,
            "error": "Can't reach the Grandpa account service. Check the internet.",
        }


def status(refresh: bool = False, http: Any = None) -> dict[str, Any]:
    """The account as the app shows it; ``refresh`` re-reads the plan online."""
    data = _read()
    if not refresh or not data.get("token"):
        return _public(data)
    try:
        token = _unprotect(data["token"])
        with _client(http) as c:
            r = c.post(
                f"{SUPABASE_URL}/auth/v1/token",
                params={"grant_type": "refresh_token"},
                headers=_headers(),
                json={"refresh_token": token},
            )
            if r.status_code in (400, 401):
                sign_out()
                return {**_public({}), "expired": True}
            if r.status_code != 200:
                return _public(data)
            return _save_session(c, r.json())
    except Exception as exc:  # offline: keep the last known plan
        log.info("account refresh skipped: %s", exc)
        return _public(data)


def sign_out() -> dict[str, Any]:
    try:
        _store().unlink()
    except FileNotFoundError:
        pass
    except OSError as exc:
        log.warning("could not remove account file: %s", exc)
    return _public({})


__all__ = ["current_plan", "sign_in", "sign_out", "sign_up", "status", "SIGN_UP_PAGE"]
