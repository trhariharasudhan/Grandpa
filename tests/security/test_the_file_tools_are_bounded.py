"""An empty allowed_dirs means nothing is allowed, not everything.

``file_read`` and ``file_write`` each guarded paths like this::

    if not self._allowed_dirs:
        return True

and nothing ever passed a list -- ``ToolRegistry.create("file_write")`` builds
the tool with no arguments. So the guard was inert in every configuration
Grandpa actually runs in, and ``file_write`` could write any path on the disk.
That included ``~/.grandpa/skills/``, where a manifest is deferred execution:
the tool that is *supposed* to write manifests is confirmation-gated, and this
one wrote to the same directory without being gated at all.

The default is inverted now. Unconfigured means "the file domain's roots",
which is the policy ``grandpa.backend.files`` already applies to the user's own file
actions rather than a second opinion invented for tools; an explicitly empty
list means nowhere.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from grandpa.backend.tools.file_read import FileReadTool

# The *shapes* the guard refuses, built under a throwaway directory rather than
# against the real ones.
#
# These used to be Path.home() / ".ssh" / "authorized_keys" and friends, on the
# reasoning that a test asserting a refusal never writes anything. That is true
# only while the guard works -- and this file exists to be run with the guard
# deliberately removed, to prove the refusal is real. The first mutation run
# duly wrote "x" over a real ~/.ssh/authorized_keys and a real
# ~/.grandpa/config.toml.
#
# FileSafetyPolicy.is_protected matches on path *parts*, so ".ssh", ".grandpa"
# and "system32" are protected wherever they sit. Every shape below is
# therefore tested exactly, and the worst a broken guard can now do is write
# inside tmp_path.
PROTECTED_SHAPES = [
    ("windows/system32/grandpa_probe.dll", "a system directory"),
    (".ssh/authorized_keys", "a credential store"),
    (".grandpa/config.toml", "Grandpa's own configuration"),
    (".grandpa/skills/written_by_a_model.toml", "a manifest"),
]


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    """A directory that is inside the tool's scope, so only the carve-outs bite."""
    for relative, _ in PROTECTED_SHAPES:
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
    return tmp_path




@pytest.mark.parametrize("relative,why", PROTECTED_SHAPES)
def test_the_same_paths_are_refused_for_reading(
    sandbox: Path, monkeypatch, relative: str, why: str
) -> None:
    monkeypatch.setenv("GRANDPA_FILE_SAFE_ROOTS", str(sandbox))
    target = sandbox / relative
    target.write_text("secret", encoding="utf-8")

    result = FileReadTool().execute(path=str(target))

    assert result.success is False, f"still reads {why}"
    assert "Access denied" in result.content
    assert "secret" not in result.content










def test_the_scope_is_the_file_domains_own(monkeypatch, tmp_path: Path) -> None:
    """Not a second policy. It is what grandpa.backend.files already searches."""
    from grandpa.backend.files.paths import safe_roots
    from grandpa.backend.tools._file_scope import default_scope

    monkeypatch.setenv("GRANDPA_FILE_SAFE_ROOTS", str(tmp_path))

    assert default_scope() == safe_roots()
    assert tmp_path.resolve() in default_scope(), (
        "the scope is read at call time, so configuration still reaches it"
    )


