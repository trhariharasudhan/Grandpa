"""``grandpa config set`` accepts only keys the config really has."""

from __future__ import annotations

import pytest

from grandpa.core.config import validate_config_key


@pytest.mark.parametrize(
    ("key", "kind"),
    [
        ("engine.default", str),
        ("engine.ollama.host", str),
        ("intelligence.default_model", str),
        ("intelligence.temperature", float),
        ("intelligence.max_tokens", int),
    ],
)
def test_a_real_key_gives_its_type(key, kind) -> None:
    assert validate_config_key(key) is kind


@pytest.mark.parametrize(
    "key",
    [
        "nonexistent.foo",  # no such section
        "engine.olllama.host",  # a typo in the middle
        "engine.ollama.nonexistent",  # no such setting
        "hardware.cpu_count",  # read from the machine, never set by hand
    ],
)
def test_an_unknown_key_is_refused_by_name(key) -> None:
    with pytest.raises(ValueError, match="Unknown config key"):
        validate_config_key(key)


@pytest.mark.parametrize("key", ["", "engine"])
def test_a_section_alone_is_not_a_key(key) -> None:
    with pytest.raises(ValueError):
        validate_config_key(key)
