"""The app's Files view: browse a folder the user opened, read files, see Git changes.

Read-only by design. Writing, deleting or running anything still goes through
Grandpa's action layer (with its risk levels and yes/no questions); this view
only shows what is there.

Safety rules:

* Only folders the user picked in the folder dialog during this run are
  open (``roots``). Every path asked for is resolved (symlinks and ``..``
  included) and must sit inside one of them.
* Files are read up to :data:`MAX_READ` bytes and only when they look like
  text.
* Git is run with fixed arguments only (``git diff``), never anything from
  the page, inside an open root, without a shell.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

MAX_READ = 256 * 1024
MAX_ENTRIES = 500
MAX_DIFF = 400 * 1024
SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".idea",
    ".vs",
}


class Workspace:
    def __init__(self) -> None:
        self.roots: list[Path] = []

    # --- roots ------------------------------------------------------------------------

    def open_root(self, folder: Any) -> dict[str, Any] | None:
        """Add a folder the user picked in the dialog (the only way in)."""
        try:
            root = Path(str(folder)).resolve(strict=True)
        except (OSError, RuntimeError):
            return None
        if not root.is_dir():
            return None
        if root not in self.roots:
            self.roots.append(root)
        return {"path": str(root), "name": root.name or str(root)}

    def _inside(self, path: Any) -> Path | None:
        """``path`` resolved, if it is inside an open root; else None."""
        try:
            target = Path(str(path)).resolve(strict=True)
        except (OSError, RuntimeError, ValueError):
            return None
        for root in self.roots:
            if target == root or root in target.parents:
                return target
        return None

    def _root_of(self, target: Path) -> Path | None:
        for root in self.roots:
            if target == root or root in target.parents:
                return root
        return None

    # --- reading ----------------------------------------------------------------------

    def list_dir(self, path: Any) -> dict[str, Any]:
        folder = self._inside(path)
        if folder is None or not folder.is_dir():
            return {"ok": False, "error": "That folder is not open in Files."}
        entries: list[dict[str, Any]] = []
        try:
            children = sorted(
                folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())
            )
        except OSError as exc:
            return {"ok": False, "error": f"Can't read this folder: {exc.strerror}"}
        for child in children:
            if child.name in SKIP_DIRS or child.name.startswith("."):
                continue
            try:
                is_dir = child.is_dir()
                size = 0 if is_dir else child.stat().st_size
            except OSError:
                continue
            entries.append(
                {"name": child.name, "path": str(child), "dir": is_dir, "size": size}
            )
            if len(entries) >= MAX_ENTRIES:
                break
        return {"ok": True, "path": str(folder), "entries": entries}

    def read_text(self, path: Any) -> dict[str, Any]:
        target = self._inside(path)
        if target is None or not target.is_file():
            return {"ok": False, "error": "That file is not in an open folder."}
        try:
            size = target.stat().st_size
            with target.open("rb") as handle:
                raw = handle.read(MAX_READ)
        except OSError as exc:
            return {"ok": False, "error": f"Can't read this file: {exc.strerror}"}
        if b"\x00" in raw[:8192]:
            return {"ok": False, "error": "This looks like a binary file; no preview."}
        text = raw.decode("utf-8", errors="replace").replace("\r\n", "\n")
        return {
            "ok": True,
            "path": str(target),
            "name": target.name,
            "text": text,
            "cut": size > MAX_READ,
            "size": size,
        }

    def git_diff(self, path: Any) -> dict[str, Any]:
        """Uncommitted changes of the Git repository the path is in."""
        target = self._inside(path)
        if target is None:
            return {"ok": False, "error": "Open a folder in Files first."}
        root = self._root_of(target)
        folder = target if target.is_dir() else target.parent
        try:
            done = subprocess.run(
                [
                    "git",
                    "-C",
                    str(folder),
                    "diff",
                    "--no-color",
                    "--no-ext-diff",
                    "HEAD",
                ],
                capture_output=True,
                timeout=20,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except FileNotFoundError:
            return {"ok": False, "error": "Git is not installed."}
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"ok": False, "error": f"Git did not answer: {exc}"}
        if done.returncode != 0:
            return {"ok": False, "error": "This folder is not a Git repository."}
        text = done.stdout[:MAX_DIFF].decode("utf-8", errors="replace")
        return {
            "ok": True,
            "root": str(root),
            "diff": text,
            "cut": len(done.stdout) > MAX_DIFF,
        }


__all__ = ["MAX_READ", "Workspace"]
