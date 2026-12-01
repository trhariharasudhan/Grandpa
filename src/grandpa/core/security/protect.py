"""Small protections used across Grandpa.

- :func:`private_dir` / :func:`private_file` create Grandpa's data folders and
  files so only the current user can read them (on Windows the profile folder
  already does that, and ``chmod`` is allowed to fail).
- :func:`is_secret_file` says whether a path looks like a key, password or
  ``.env`` file that Grandpa must never edit or show.
- :func:`hide_secrets` blanks API keys and tokens out of text before it goes
  into a log.
"""

from __future__ import annotations

import os
import re
from fnmatch import fnmatch
from pathlib import Path
from typing import Union

PathLike = Union[str, Path]


def _restrict(path: Path, mode: int) -> None:
    try:
        os.chmod(path, mode)
    except (PermissionError, NotImplementedError):
        pass


def private_dir(path: Path) -> Path:
    """Make ``path`` (and its parents) and limit it to the current user."""
    path.mkdir(parents=True, exist_ok=True)
    _restrict(path, 0o700)
    return path


def private_file(path: Path) -> Path:
    """Make sure ``path`` exists, in a private folder, readable by the user only."""
    private_dir(path.parent)
    path.touch(exist_ok=True)
    _restrict(path, 0o600)
    return path


# File names that hold keys or passwords. Matched against the file's name,
# case-insensitively, so ``Server.PEM`` counts too.
SECRET_FILE_NAMES: tuple[str, ...] = (
    ".env",
    ".env.*",
    "*.env",
    ".secret",
    "*.secrets",
    "credentials.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.jks",
    "id_rsa",
    "id_ed25519",
    ".htpasswd",
    ".pgpass",
    ".netrc",
)


def is_secret_file(path: PathLike) -> bool:
    """True when the file's name looks like it holds a key or password."""
    name = Path(path).name.lower()
    return any(fnmatch(name, pattern) for pattern in SECRET_FILE_NAMES)


# What a leaked secret looks like in a log line, and the label it is
# replaced with.
_SECRET_SHAPES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("grandpa_key", re.compile(r"gp_(?:sk|dev)_[A-Za-z0-9_\-]{16,}")),
    ("api_key", re.compile(r"sk-[A-Za-z0-9_\-]{20,}")),
    ("aws_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github_token", re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}")),
    ("slack_token", re.compile(r"xox[abpr]-[0-9A-Za-z\-]+")),
    ("hf_token", re.compile(r"hf_[A-Za-z0-9]{30,}")),
    ("bearer", re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-.=]{20,}")),
)


def hide_secrets(text: str) -> str:
    """Replace anything that looks like a key or token with ``[hidden:<kind>]``."""
    for kind, shape in _SECRET_SHAPES:
        text = shape.sub(f"[hidden:{kind}]", text)
    return text


__all__ = [
    "SECRET_FILE_NAMES",
    "hide_secrets",
    "is_secret_file",
    "private_dir",
    "private_file",
]
