"""Update check: compares versions, offers only our own links, once a day."""

from __future__ import annotations

import pytest

from grandpa.frontend.app import updates


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


class Http:
    def __init__(self, status=200, body=None):
        self.status, self.body, self.calls = status, body or {}, 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return None

    def get(self, url, headers=None):
        self.calls += 1
        assert url == updates.VERSION_URL
        return Resp(self.status, self.body)


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(updates.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(updates, "current_version", lambda: "1.0.1")


@pytest.mark.parametrize(
    ("latest", "current", "newer"),
    [
        ("1.0.2", "1.0.1", True),
        ("1.1", "1.0.9", True),
        ("1.0.1", "1.0.1", False),
        ("1.0.0", "1.0.1", False),
        ("v2.0.0", "1.9.9", True),
        ("1.0.10", "1.0.9", True),
    ],
)
def test_is_newer(latest, current, newer) -> None:
    assert updates.is_newer(latest, current) is newer


def test_update_found_and_link_is_ours() -> None:
    r = updates.check(
        force=True,
        http=Http(body={"version": "1.0.2", "download": "https://evil.example/x.exe"}),
    )
    assert r["update"] is True and r["latest"] == "1.0.2"
    assert r["url"] == updates.DOWNLOAD_PAGE


def test_checked_once_a_day() -> None:
    first = Http(body={"version": "1.0.1"})
    assert updates.check(force=True, http=first)["update"] is False
    second = Http(body={"version": "9.9.9"})
    r = updates.check(http=second)
    assert r["skipped"] is True and second.calls == 0


def test_offline_is_plain() -> None:
    assert "error" in updates.check(force=True, http=Http(status=500))
