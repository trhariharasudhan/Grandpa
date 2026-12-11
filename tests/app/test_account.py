"""The Grandpa account: sign-in, plan, token kept off the page."""

from __future__ import annotations

import json

import pytest

from grandpa.frontend.app import account, ui_prefs


class FakeResponse:
    def __init__(self, status: int, body) -> None:
        self.status_code = status
        self._body = body

    def json(self):
        return self._body


class FakeHttp:
    def __init__(self, token_status: int = 200, plan: str = "pro") -> None:
        self.token_status = token_status
        self.plan = plan
        self.calls: list[tuple[str, dict]] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        return None

    def post(self, url, params=None, headers=None, json=None):
        self.calls.append((url, json or {}))
        if self.token_status != 200:
            return FakeResponse(
                self.token_status, {"error_description": "Invalid login credentials"}
            )
        return FakeResponse(
            200,
            {
                "access_token": "a",
                "refresh_token": "r-123",
                "user": {"id": "u1", "email": "c@x.io"},
            },
        )

    def get(self, url, params=None, headers=None):
        assert headers["Authorization"] == "Bearer a"
        return FakeResponse(
            200, [{"email": "c@x.io", "full_name": "Captain", "plan": self.plan}]
        )


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(account.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(ui_prefs.Path, "home", lambda: tmp_path)
    return tmp_path


def test_sign_in_keeps_plan_and_never_shows_the_token(home) -> None:
    r = account.sign_in("c@x.io", "Pass-Phrase-9137", http=FakeHttp())
    assert r["ok"] and r["plan"] == "pro" and r["name"] == "Captain"
    assert "token" not in r and "r-123" not in json.dumps(r)
    stored = (home / ".grandpa" / "account.json").read_text()
    assert "Pass-Phrase-9137" not in stored
    assert account.current_plan() == "pro"
    assert account.status()["signed_in"] is True


def test_wrong_password_is_plain(home) -> None:
    r = account.sign_in("c@x.io", "bad", http=FakeHttp(token_status=400))
    assert r == {"ok": False, "error": "Wrong email or password."}
    assert account.current_plan() == "free"


def test_missing_fields_and_sign_out(home) -> None:
    assert account.sign_in("", "", http=FakeHttp())["ok"] is False
    account.sign_in("c@x.io", "pw", http=FakeHttp())
    assert account.sign_out()["signed_in"] is False
    assert account.current_plan() == "free"


def test_refresh_updates_plan_and_expired_signs_out(home) -> None:
    account.sign_in("c@x.io", "pw", http=FakeHttp(plan="free"))
    assert account.status(refresh=True, http=FakeHttp(plan="max"))["plan"] == "max"
    st = account.status(refresh=True, http=FakeHttp(token_status=401))
    assert st["signed_in"] is False and st["expired"] is True


def test_ui_prefs_only_known_fonts(home) -> None:
    assert ui_prefs.load()["font"] == "grandpa"
    assert ui_prefs.save({"font": "serif"}) is True
    assert ui_prefs.load()["font"] == "serif"
    assert ui_prefs.save({"font": "../evil"}) is False
    assert ui_prefs.save("x") is False


class SignUpHttp(FakeHttp):
    def __init__(self, status=200, body=None):
        super().__init__()
        self.status, self.body = status, body or {}

    def post(self, url, params=None, headers=None, json=None):
        self.calls.append((url, json or {}))
        if url.endswith("/signup"):
            return FakeResponse(self.status, self.body)
        return super().post(url, params, headers, json)


def test_sign_up_waits_for_email_confirmation(home) -> None:
    http = SignUpHttp(body={"id": "u1", "email": "new@x.io"})
    r = account.sign_up("new@x.io", "long-enough-pw", "Captain", http=http)
    assert r["ok"] and r["confirm"] and "new@x.io" in r["message"]
    assert http.calls[0][1]["data"] == {"full_name": "Captain"}
    assert account.status()["signed_in"] is False


def test_sign_up_signs_in_when_no_confirmation_needed(home) -> None:
    body = {
        "access_token": "a",
        "refresh_token": "r-9",
        "user": {"id": "u1", "email": "c@x.io"},
    }
    r = account.sign_up("c@x.io", "long-enough-pw", http=SignUpHttp(body=body))
    assert r["ok"] and r["signed_in"] and "r-9" not in str(r)


def test_sign_up_checks_input_and_existing_email(home) -> None:
    assert account.sign_up("bad", "long-enough-pw", http=SignUpHttp())["ok"] is False
    assert "8" in account.sign_up("a@b.co", "short", http=SignUpHttp())["error"]
    taken = SignUpHttp(status=422, body={"msg": "User already registered"})
    assert (
        "Sign in instead"
        in account.sign_up("a@b.co", "long-enough-pw", http=taken)["error"]
    )
