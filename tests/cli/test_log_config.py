"""The ``grandpa`` logger: warnings by default, never a key in the output."""

from __future__ import annotations

import logging

import pytest

from grandpa.frontend.cli.log_config import setup_logging


@pytest.fixture(autouse=True)
def _close_handlers():
    yield
    logger = logging.getLogger("grandpa")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


@pytest.mark.parametrize(
    ("verbose", "quiet", "level"),
    [
        (False, False, logging.WARNING),
        (True, False, logging.DEBUG),
        (False, True, logging.ERROR),
        (True, True, logging.ERROR),  # quiet wins
    ],
)
def test_the_level_follows_the_flags(verbose, quiet, level) -> None:
    logger = setup_logging(verbose=verbose, quiet=quiet)
    assert logger.name == "grandpa" and logger.level == level


def test_a_file_is_written_only_when_asked(tmp_path) -> None:
    plain = setup_logging()
    assert not [h for h in plain.handlers if hasattr(h, "baseFilename")]
    with_file = setup_logging(log_file=tmp_path / "cli.log")
    assert [h for h in with_file.handlers if hasattr(h, "baseFilename")]


def test_keys_are_hidden_in_the_log_file(tmp_path) -> None:
    log = tmp_path / "cli.log"
    logger = setup_logging(log_file=log)
    logger.warning("using key sk-ant-abcdefghijklmnopqrstuvwxyz0123456789")
    for handler in logger.handlers:
        handler.flush()
    written = log.read_text(encoding="utf-8")
    assert "using key" in written
    assert "abcdefghijklmnopqrstuvwxyz0123456789" not in written
