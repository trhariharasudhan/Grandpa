"""Logging for the ``grandpa`` command: quiet by default, keys never written."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional, Union

from grandpa.core.security.protect import hide_secrets, private_dir

LOG_FILE_NAME = "cli.log"
_MAX_BYTES = 5 * 1024 * 1024
_KEEP = 3


class SanitizingFormatter(logging.Formatter):
    """Formats a record, then hides anything that looks like a key or token."""

    def format(self, record: logging.LogRecord) -> str:
        return hide_secrets(super().format(record))


def setup_logging(
    verbose: bool = False,
    quiet: bool = False,
    log_file: Optional[Union[str, Path]] = None,
) -> logging.Logger:
    """Set up the ``grandpa`` logger and return it.

    Warnings only by default; ``verbose`` shows debug lines, ``quiet`` shows
    errors only (and wins over ``verbose``). With ``verbose`` or an explicit
    ``log_file``, everything also goes to a rotating file
    (``~/.grandpa/cli.log`` unless a path is given).
    """
    logger = logging.getLogger("grandpa")
    logger.handlers.clear()

    level = logging.ERROR if quiet else logging.DEBUG if verbose else logging.WARNING
    logger.setLevel(level)

    screen = logging.StreamHandler()
    screen.setLevel(level)
    screen.setFormatter(SanitizingFormatter("%(levelname)s %(name)s: %(message)s"))
    logger.addHandler(screen)

    if verbose or log_file is not None:
        if log_file is None:
            from grandpa.core.config import DEFAULT_CONFIG_DIR

            log_file = private_dir(DEFAULT_CONFIG_DIR) / LOG_FILE_NAME
        to_file = RotatingFileHandler(
            str(log_file), maxBytes=_MAX_BYTES, backupCount=_KEEP
        )
        to_file.setLevel(logging.DEBUG)
        to_file.setFormatter(
            SanitizingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        logger.addHandler(to_file)

    return logger
