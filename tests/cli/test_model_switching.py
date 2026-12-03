"""/model: every installed Grandpa model, forgiving names, and the memory fallback."""

from __future__ import annotations

from types import SimpleNamespace

from grandpa.frontend.cli.chat_cmd import _smaller_model_that_fits
from grandpa.frontend.cli.interactive_tui import model_menu, resolve_model_tag

INSTALLED = [
    "odin-brain:latest",
    "odin-fast:latest",
    "odin-mini:latest",
    "odin-coder:latest",
    "odin-general:latest",
    "odin-light:latest",
    "qwen:latest",
    "qwen2.5:0.5b-instruct-q4_K_M",
    "nomic-embed-text:latest",
]


def test_names_are_forgiving() -> None:
    assert resolve_model_tag("brain", INSTALLED) == "odin-brain:latest"
    assert resolve_model_tag("odin-fast", INSTALLED) == "odin-fast:latest"
    assert resolve_model_tag("GRANDPA-FAST:LATEST", INSTALLED) == "odin-fast:latest"
    assert resolve_model_tag("general", INSTALLED) == "odin-general:latest"
    assert resolve_model_tag("qwen", INSTALLED) == "qwen:latest"
    assert resolve_model_tag("nonsense", INSTALLED) is None


def test_the_menu_lists_every_grandpa_model() -> None:
    rows = model_menu(INSTALLED, "odin-brain:latest")
    tags = [tag for tag, _label, _ok in rows]
    for wanted in (
        "odin-mini:latest",
        "odin-fast:latest",
        "odin-brain:latest",
        "odin-coder:latest",
        "odin-general:latest",
        "odin-light:latest",
        "qwen:latest",
    ):
        assert wanted in tags
    assert "nomic-embed-text:latest" not in tags  # embeddings are not for chat
    assert "qwen2.5:0.5b-instruct-q4_K_M" not in tags  # old name of Mini
    current = next(label for tag, label, _ in rows if tag == "odin-brain:latest")
    assert current.startswith("*") and "needs ~8 GB" in current
    eyes = next(row for row in rows if row[0] == "odin-eyes:latest")
    assert eyes[2] is False and "not installed" in eyes[1]
    assert tags.index("odin-general:latest") < tags.index("qwen:latest")


def _engine(installed):
    return SimpleNamespace(list_models=lambda: list(installed))


def test_out_of_memory_falls_back_to_the_next_smaller_model() -> None:
    oom = RuntimeError("Ollama could not load x because available memory is too low.")
    assert (
        _smaller_model_that_fits(_engine(INSTALLED), "odin-brain:latest", oom)
        == "odin-fast:latest"
    )
    assert (
        _smaller_model_that_fits(_engine(INSTALLED), "odin-fast:latest", oom)
        == "odin-mini:latest"
    )
    # Fast missing: brain goes straight to mini.
    no_fast = [m for m in INSTALLED if "fast" not in m]
    assert (
        _smaller_model_that_fits(_engine(no_fast), "odin-brain:latest", oom)
        == "odin-mini:latest"
    )
    assert (
        _smaller_model_that_fits(_engine(INSTALLED), "odin-mini:latest", oom) is None
    )


def test_other_load_errors_are_not_retried() -> None:
    broken = RuntimeError("Ollama could not load x: unknown model architecture")
    assert (
        _smaller_model_that_fits(_engine(INSTALLED), "odin-brain:latest", broken)
        is None
    )
