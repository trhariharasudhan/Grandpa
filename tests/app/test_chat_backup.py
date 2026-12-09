"""The copy of the app's chats in Grandpa's folder (app/chat_backup.py)."""

from __future__ import annotations

import json

import pytest

from grandpa.frontend.app import chat_backup


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setattr(chat_backup, "backup_dir", lambda: tmp_path / "chats")


def _db(text: str) -> str:
    return json.dumps(
        {"current": "c", "chats": [{"id": "c", "messages": [{"text": text}]}]}
    )


def test_round_trip_and_previous_copy_kept(tmp_path) -> None:
    assert chat_backup.save(_db("one")) is True
    assert chat_backup.save(_db("two")) is True
    assert json.loads(chat_backup.load())["chats"][0]["messages"][0]["text"] == "two"
    prev = (tmp_path / "chats" / "app-chats.prev.json").read_text(encoding="utf-8")
    assert "one" in prev


def test_rejects_what_is_not_a_chat_list() -> None:
    assert chat_backup.save("not json") is False
    assert chat_backup.save(json.dumps({"chats": "x"})) is False
    assert chat_backup.save(123) is False
    assert chat_backup.load() == ""


def test_broken_main_copy_falls_back_to_previous(tmp_path) -> None:
    chat_backup.save(_db("one"))
    chat_backup.save(_db("two"))
    (tmp_path / "chats" / "app-chats.json").write_text("{broken", encoding="utf-8")
    assert "one" in chat_backup.load()
