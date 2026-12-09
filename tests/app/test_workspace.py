"""The app's read-only Files view (grandpa.frontend.app.workspace)."""

from __future__ import annotations

import shutil
import subprocess

import pytest

from grandpa.frontend.app.workspace import MAX_READ, Workspace


@pytest.fixture
def ws(tmp_path):
    root = tmp_path / "proj"
    (root / "src").mkdir(parents=True)
    (root / "src" / "main.py").write_text("print('hi')\n", encoding="utf-8")
    (root / "node_modules").mkdir()
    (root / ".secret").write_text("x", encoding="utf-8")
    (root / "pic.bin").write_bytes(b"\x00\x01\x02")
    w = Workspace()
    assert w.open_root(root)["name"] == "proj"
    return w, root, tmp_path


def test_lists_folders_first_and_skips_noise(ws) -> None:
    w, root, _ = ws
    r = w.list_dir(root)
    names = [e["name"] for e in r["entries"]]
    assert r["ok"] and names[0] == "src"
    assert "node_modules" not in names and ".secret" not in names


def test_reads_text_but_not_binary(ws) -> None:
    w, root, _ = ws
    assert w.read_text(root / "src" / "main.py")["text"] == "print('hi')\n"
    assert w.read_text(root / "pic.bin")["ok"] is False


def test_nothing_outside_an_open_folder(ws) -> None:
    w, root, tmp = ws
    outside = tmp / "other.txt"
    outside.write_text("private", encoding="utf-8")
    assert w.read_text(outside)["ok"] is False
    assert w.read_text(root / ".." / "other.txt")["ok"] is False
    assert w.list_dir(tmp)["ok"] is False


def test_big_files_are_cut(ws) -> None:
    w, root, _ = ws
    big = root / "big.txt"
    big.write_text("a" * (MAX_READ + 10), encoding="utf-8")
    r = w.read_text(big)
    assert r["cut"] is True and len(r["text"]) == MAX_READ


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
@pytest.mark.real_actions(reason="runs git only inside a pytest tmp folder")
def test_git_diff_shows_uncommitted_changes(ws) -> None:
    w, root, _ = ws

    def run(*args: str) -> None:
        subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "-c",
                "user.email=t@t",
                "-c",
                "user.name=t",
                *args,
            ],
            check=True,
            capture_output=True,
        )

    run("init", "-q")
    run("add", "src")
    run("commit", "-qm", "one")
    (root / "src" / "main.py").write_text("print('bye')\n", encoding="utf-8")
    r = w.git_diff(root / "src" / "main.py")
    assert r["ok"] and "+print('bye')" in r["diff"]


def test_git_diff_needs_an_open_folder(tmp_path) -> None:
    assert Workspace().git_diff(tmp_path)["ok"] is False
