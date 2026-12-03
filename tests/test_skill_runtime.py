from __future__ import annotations

import pytest

from grandpa.skills.runtime.registry import (
    SkillRegistryError,
    clear_skills,
    ensure_default_skills_registered,
    execute_skill,
    get_skill,
    list_categories,
    register_skill,
)
from grandpa.skills.runtime.runtime import (
    RuntimeSkill,
    SkillExecutionContext,
    SkillResult,
)


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_skills()
    yield
    clear_skills()


def test_register_duplicate_skill_is_blocked():
    skill = RuntimeSkill(
        name="test.echo",
        description="Echo test",
        category="system",
        risk_level="LOW",
        approval_required=False,
        executor=lambda params, context: SkillResult(
            ok=True, status="completed", message="ok"
        ),
    )
    register_skill(skill)

    with pytest.raises(SkillRegistryError):
        register_skill(skill)


def test_default_skills_register_and_execute_pc_summary(monkeypatch):
    def fake_desktop_action(payload):
        class Response:
            ok = True
            status = "completed"
            message = "Desktop summary ready."
            evidence = {"monitors": 1}
            action_id = None
            risk_level = "LOW"
            approval_required = False
            error = None

        return Response()

    # The desktop runtime skills reach the action layer now, not
    # pc_control, so the stand-in replaces the layer runner.
    monkeypatch.setattr(
        "grandpa.backend.desktop.layer_runner.run_through_the_layer",
        fake_desktop_action,
    )
    ensure_default_skills_registered()

    skill = get_skill("desktop summary")
    assert skill.name == "desktop.summary"
    assert "desktop" in {item["name"] for item in list_categories()}

    result = execute_skill(
        "desktop.summary", context=SkillExecutionContext(source="test", dry_run=True)
    )
    assert result.ok is True
    assert result.message == "Desktop summary ready."
    assert result.data["evidence"]["monitors"] == 1


def test_approval_required_skill_does_not_execute_without_approval():
    called = False

    def executor(params, context):
        nonlocal called
        called = True
        return SkillResult(ok=True, status="completed", message="typed")

    register_skill(
        RuntimeSkill(
            name="desktop.type_test",
            description="Type test",
            category="desktop",
            risk_level="MEDIUM",
            approval_required=True,
            executor=executor,
        )
    )

    result = execute_skill(
        "desktop.type_test", context=SkillExecutionContext(source="test")
    )
    assert result.status == "approval_required"
    assert result.approval_required is True
    assert called is False
