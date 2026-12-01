"""Grandpa's security helpers.

- :mod:`grandpa.core.security.secret_store` keeps keys and tokens encrypted.
- :mod:`grandpa.core.security.protect` makes private folders, spots secret
  files and hides keys in log text.

Whether an action may run is decided in the action layer
(:mod:`grandpa.backend.action_layer`), not here.
"""

from grandpa.core.security.protect import (
    hide_secrets,
    is_secret_file,
    private_dir,
    private_file,
)

__all__ = ["hide_secrets", "is_secret_file", "private_dir", "private_file"]
