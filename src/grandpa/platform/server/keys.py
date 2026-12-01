"""Where the server key lives between runs.

Order: ``GRANDPA_API_KEY`` in the environment, then the encrypted secret
store (DPAPI on Windows), then ``[server.auth] api_key`` in config.toml. A key
found in plain text in config.toml is moved into the encrypted store and
blanked in the file.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from grandpa.platform.server.access import api_key_from_env, new_api_key

logger = logging.getLogger(__name__)

SECRET_NAME = "server.api_key"


def config_file() -> Path:
    from grandpa.platform.core.config import DEFAULT_CONFIG_DIR

    return Path(os.environ.get("GRANDPA_CONFIG", DEFAULT_CONFIG_DIR / "config.toml"))


def _edit_config_key(value: str) -> bool:
    """Set ``[server.auth] api_key`` in config.toml (``""`` clears it)."""
    import tomlkit

    path = config_file()
    try:
        doc = (
            tomlkit.parse(path.read_text(encoding="utf-8-sig"))
            if path.exists()
            else tomlkit.document()
        )
        server = doc.setdefault("server", tomlkit.table())
        auth = server.setdefault("auth", tomlkit.table())
        auth["api_key"] = value
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(tomlkit.dumps(doc), encoding="utf-8")
        return True
    except (OSError, ValueError, AttributeError) as exc:
        logger.debug("config.toml not updated: %s", type(exc).__name__)
        return False


def _secure_store():
    from grandpa.platform.security.secret_store import SecretStore, SecretStoreError

    try:
        store = SecretStore()
        return store if store.secure else None
    except SecretStoreError as exc:
        logger.debug("Secret store unavailable: %s", exc)
        return None


def saved_api_key(config) -> str:
    """The key to use, or ``""`` when none has been made yet."""
    from_env = api_key_from_env()
    if from_env:
        return from_env
    in_config = (config.server.auth.api_key or "").strip()
    store = _secure_store()
    if store is None:
        return in_config
    if in_config:
        store.set(SECRET_NAME, in_config)
        if store.get(SECRET_NAME) == in_config:
            _edit_config_key("")
        return in_config
    return (store.get(SECRET_NAME) or "").strip()


def make_api_key() -> tuple[str, str]:
    """Create and keep a new key. Returns ``(key, where it was kept)``."""
    key = new_api_key()
    store = _secure_store()
    if store is not None:
        store.set(SECRET_NAME, key)
        return key, f"the {store.describe()} store (grandpa vault get {SECRET_NAME})"
    if _edit_config_key(key):
        return key, str(config_file())
    return key, ""


__all__ = ["SECRET_NAME", "config_file", "make_api_key", "saved_api_key"]
