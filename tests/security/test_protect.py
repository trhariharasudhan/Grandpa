"""Own protections: private folders, secret-file names, hidden keys."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from grandpa.core.security.protect import (
    hide_secrets,
    is_secret_file,
    private_dir,
    private_file,
)


def test_private_dir_creates_parents(tmp_path: Path) -> None:
    target = private_dir(tmp_path / "a" / "b")
    assert target.is_dir()


def test_private_file_creates_an_empty_file(tmp_path: Path) -> None:
    target = private_file(tmp_path / "x" / "note.txt")
    assert target.is_file()
    assert target.read_text() == ""


def test_private_file_keeps_existing_content(tmp_path: Path) -> None:
    target = tmp_path / "keep.txt"
    target.write_text("hello")
    private_file(target)
    assert target.read_text() == "hello"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")
def test_modes_are_user_only(tmp_path: Path) -> None:
    folder = private_dir(tmp_path / "p")
    file = private_file(folder / "f")
    assert oct(os.stat(folder).st_mode & 0o777) == oct(0o700)
    assert oct(os.stat(file).st_mode & 0o777) == oct(0o600)


@pytest.mark.parametrize(
    "name",
    [
        ".env",
        ".env.local",
        "prod.env",
        "server.pem",
        "SERVER.PEM",
        "id_rsa",
        "credentials.json",
        "app.key",
        ".netrc",
        "store.p12",
    ],
)
def test_secret_files_are_spotted(name: str) -> None:
    assert is_secret_file(Path("some") / "dir" / name)


@pytest.mark.parametrize("name", ["main.py", "README.md", "keyboard.txt", "envoy.py"])
def test_ordinary_files_are_not(name: str) -> None:
    assert not is_secret_file(name)


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("key sk-" + "a" * 30, "api_key"),
        ("aws AKIA" + "A" * 16, "aws_key"),
        ("gh ghp_" + "b" * 36, "github_token"),
        ("slack xoxb-123-abc", "slack_token"),
        ("hf hf_" + "c" * 34, "hf_token"),
        ("Authorization: Bearer " + "d" * 30, "bearer"),
        ("server gp_sk_" + "e" * 24, "grandpa_key"),
    ],
)
def test_keys_are_hidden(text: str, kind: str) -> None:
    out = hide_secrets(text)
    assert f"[hidden:{kind}]" in out


def test_plain_text_is_untouched() -> None:
    line = "volume set to 40, brightness 70"
    assert hide_secrets(line) == line
