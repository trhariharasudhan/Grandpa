"""Guide skills: SKILL.md folders Grandpa lists, shows and runs."""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from grandpa.frontend.cli.skill_cmd import skill
from grandpa.skills.guides import (
    LIBRARY,
    GuideError,
    find_guides,
    read_guide,
    register_guides,
)


def _write(
    folder: Path, name: str, description: str = "Does a thing.", body: str = "Step one."
) -> Path:
    target = folder / name
    target.mkdir(parents=True, exist_ok=True)
    (target / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n",
        encoding="utf-8",
    )
    return target


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("GRANDPA_HOME", str(tmp_path))
    return tmp_path


def test_built_in_guides_all_read():
    for skill_md in LIBRARY.glob("*/SKILL.md"):
        guide = read_guide(skill_md, built_in=True)
        assert guide.name == skill_md.parent.name
        assert guide.instructions


def test_front_matter_is_required(tmp_path):
    bad = tmp_path / "SKILL.md"
    bad.write_text("no front matter", encoding="utf-8")
    with pytest.raises(GuideError, match="front matter"):
        read_guide(bad)


def test_a_bad_name_is_refused(tmp_path):
    folder = _write(tmp_path, "Bad Name")
    with pytest.raises(GuideError, match="name"):
        read_guide(folder / "SKILL.md")


def test_users_copy_wins_over_the_built_in_one(home):
    _write(home / "prompt-skills", "morning-briefing", description="My own morning.")
    guides, problems = find_guides()
    assert problems == []
    mine = [g for g in guides if g.name == "morning-briefing"]
    assert (
        len(mine) == 1
        and mine[0].description == "My own morning."
        and not mine[0].built_in
    )


def test_a_broken_skill_is_reported_not_fatal(home):
    folder = home / "prompt-skills" / "broken"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text("---\nname: broken\n---\n\nx", encoding="utf-8")
    guides, problems = find_guides()
    assert any("description" in p for p in problems)
    assert all(g.name != "broken" for g in guides)


def test_running_a_guide_returns_its_instructions(home):
    from grandpa.skills.runtime.registry import execute_skill

    _write(home / "prompt-skills", "tea-time", body="Remind about tea at four.")
    register_guides()
    result = execute_skill("tea-time")
    assert result.ok and result.message == "Remind about tea at four."


def test_cli_add_list_run_remove(home, tmp_path):
    runner = CliRunner()
    source = _write(tmp_path / "incoming", "pack-bag", body="Laptop, charger, water.")

    added = runner.invoke(skill, ["add", str(source)])
    assert added.exit_code == 0, added.output
    assert (home / "prompt-skills" / "pack-bag" / "SKILL.md").is_file()

    listed = runner.invoke(skill, ["list", "--category", "guide"])
    assert "pack-bag" in listed.output and "morning-briefing" in listed.output

    ran = runner.invoke(skill, ["run", "pack-bag"])
    assert ran.exit_code == 0 and "Laptop, charger, water." in ran.output

    removed = runner.invoke(skill, ["remove", "pack-bag", "--yes"])
    assert removed.exit_code == 0
    assert not (home / "prompt-skills" / "pack-bag").exists()


def test_built_in_guides_cannot_be_removed(home):
    result = CliRunner().invoke(skill, ["remove", "morning-briefing", "--yes"])
    assert result.exit_code != 0
    assert "only those can be removed" in result.output
