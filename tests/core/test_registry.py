"""Grandpa's catalogues: each one is a separate name -> part table."""

from __future__ import annotations

import pytest

from grandpa.core.registry import EngineRegistry, ModelRegistry, RouterPolicyRegistry


def test_a_class_is_added_with_the_decorator_and_built_by_name() -> None:
    @EngineRegistry.register("pretend-engine")
    class PretendEngine:
        def __init__(self, host: str) -> None:
            self.host = host

    assert EngineRegistry.get("pretend-engine") is PretendEngine
    built = EngineRegistry.create("pretend-engine", host="http://pc:11434")
    assert built.host == "http://pc:11434"


def test_a_name_is_taken_once_unless_replaced_on_purpose() -> None:
    ModelRegistry.register_value("odin-brain", "first")
    with pytest.raises(ValueError, match="already has an entry for 'odin-brain'"):
        ModelRegistry.register_value("odin-brain", "second")
    ModelRegistry.register_or_replace("odin-brain", "second")
    assert ModelRegistry.get("odin-brain") == "second"


def test_asking_for_a_missing_name_says_which_catalogue() -> None:
    with pytest.raises(KeyError, match="ModelRegistry does not have an entry"):
        ModelRegistry.get("nothing-here")


def test_a_plain_value_cannot_be_built() -> None:
    ModelRegistry.register_value("just-text", "hello")
    with pytest.raises(TypeError, match="not callable"):
        ModelRegistry.create("just-text")


def test_listing_and_clearing() -> None:
    ModelRegistry.register_value("mini", 1)
    ModelRegistry.register_value("brain", 2)
    assert ModelRegistry.keys() == ("mini", "brain")  # in the order added
    assert dict(ModelRegistry.items()) == {"mini": 1, "brain": 2}
    assert ModelRegistry.contains("mini") and not ModelRegistry.contains("eyes")
    ModelRegistry.clear()
    assert ModelRegistry.keys() == ()


def test_catalogues_do_not_share_names() -> None:
    ModelRegistry.register_value("same-name", "a model")
    RouterPolicyRegistry.register_value("same-name", "a policy")
    assert not EngineRegistry.contains("same-name")
    assert ModelRegistry.get("same-name") == "a model"
    assert RouterPolicyRegistry.get("same-name") == "a policy"
