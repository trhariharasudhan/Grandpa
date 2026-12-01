"""Guide skills: a folder with a ``SKILL.md``, the same format coding agents use.

A guide skill is know-how written down once:

    ---
    name: morning-briefing
    description: What to say when the user starts the day.
    ---

    Say the weather first, then today's reminders, then three headlines...

Grandpa reads guide skills from two places, the user's first:

* ``~/.grandpa/prompt-skills/<name>/SKILL.md``: skills the user adds (here or
  on the desktop app's Skills page);
* ``grandpa/skills/library/<name>/SKILL.md``: skills that ship with Grandpa.

Each one is registered as a runtime skill (category ``guide``, low risk). Running
it returns its instructions; nothing on the PC changes. The same files help a
coding agent working on Grandpa, which is why the format is shared.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from grandpa.skills.runtime.runtime import (
    RuntimeSkill,
    SkillExecutionContext,
    SkillResult,
)

LIBRARY = Path(__file__).resolve().parent / "library"
GUIDE_CATEGORY = "guide"
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class GuideError(ValueError):
    """A SKILL.md that cannot be used, with the reason."""


@dataclass(frozen=True)
class Guide:
    name: str
    description: str
    instructions: str
    path: Path
    built_in: bool


def user_dir() -> Path:
    """The user's skills, shared with the desktop app's Skills page."""
    from grandpa.core.runtime_paths import grandpa_home

    return grandpa_home() / "prompt-skills"


def read_guide(skill_md: Path, *, built_in: bool = False) -> Guide:
    """Parse one ``SKILL.md``: ``---`` front matter, then the instructions."""
    text = skill_md.read_text(encoding="utf-8-sig")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.DOTALL)
    if not match:
        raise GuideError(f"{skill_md}: no front matter (--- name / description ---)")
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip():
            fields[key.strip().lower()] = value.strip().strip("\"'")
    name = fields.get("name", "")
    if not _NAME.match(name):
        raise GuideError(f"{skill_md}: name must be lowercase words joined by '-'")
    if not fields.get("description"):
        raise GuideError(f"{skill_md}: description is missing")
    body = match.group(2).strip()
    if not body:
        raise GuideError(f"{skill_md}: the instructions are empty")
    return Guide(name, fields["description"], body, skill_md, built_in)


def find_guides() -> tuple[list[Guide], list[str]]:
    """Every readable guide (a user's copy wins over a built-in one) and the
    problems with the ones that could not be read."""
    found: dict[str, Guide] = {}
    problems: list[str] = []
    for folder, built_in in ((LIBRARY, True), (user_dir(), False)):
        if not folder.is_dir():
            continue
        for skill_md in sorted(folder.glob("*/SKILL.md")):
            try:
                guide = read_guide(skill_md, built_in=built_in)
            except (GuideError, OSError, UnicodeDecodeError) as exc:
                problems.append(str(exc))
                continue
            found[guide.name] = guide
    return sorted(found.values(), key=lambda g: g.name), problems


def as_runtime_skill(guide: Guide) -> RuntimeSkill:
    def run(_params: dict, _context: SkillExecutionContext) -> SkillResult:
        return SkillResult(
            ok=True,
            status="completed",
            message=guide.instructions,
            data={"guide": guide.name, "path": str(guide.path)},
        )

    return RuntimeSkill(
        name=guide.name,
        description=guide.description,
        category=GUIDE_CATEGORY,
        risk_level="LOW",
        approval_required=False,
        executor=run,
    )


def register_guides() -> list[str]:
    """Register every guide as a runtime skill. Returns the read problems."""
    from grandpa.skills.runtime.registry import register_skill

    guides, problems = find_guides()
    for guide in guides:
        register_skill(as_runtime_skill(guide), replace=True)
    return problems


def add_guide(source: Path) -> Guide:
    """Copy a skill folder (or a lone SKILL.md) into the user's skills."""
    import shutil

    skill_md = source / "SKILL.md" if source.is_dir() else source
    guide = read_guide(skill_md)
    target = user_dir() / guide.name
    target.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        shutil.copytree(source, target, dirs_exist_ok=True)
    else:
        shutil.copyfile(skill_md, target / "SKILL.md")
    return read_guide(target / "SKILL.md")


def remove_guide(name: str) -> bool:
    """Delete a guide the user added. Built-in guides are never touched."""
    folder = user_dir() / name
    if not (folder / "SKILL.md").is_file():
        return False
    for item in sorted(folder.rglob("*"), reverse=True):
        item.rmdir() if item.is_dir() else item.unlink()
    folder.rmdir()
    return True


__all__ = [
    "GUIDE_CATEGORY",
    "Guide",
    "GuideError",
    "add_guide",
    "as_runtime_skill",
    "find_guides",
    "read_guide",
    "register_guides",
    "remove_guide",
    "user_dir",
]
