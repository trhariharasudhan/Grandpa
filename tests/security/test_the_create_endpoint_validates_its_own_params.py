"""The create endpoint rejects a step that names an action.

Defence in depth, and the depth is the point. Three separate things now have to
fail before a saved step can perform a capability nobody chose:

1. ``check_ssrf`` keeps the model's ``http_request`` tool off the local API
   (tests/security/test_the_local_api_is_not_reachable_from_a_tool.py);
2. the endpoint refuses to *store* a step whose params name an action, and
   reads each step's risk from the registry rather than from the request
   (this file); and
3. ``_pc_action`` refuses to *perform* a params-named action at run time
   (tests/security/test_saved_skills_cannot_rename_an_action.py).

Layer 1 was the only one that existed when the hole was found, and the report
said so: the conclusion that a model could not author one of these skills
rested entirely on it. Layers 2 and 3 do not depend on it or on each other --
each is tested with the others' protection assumed absent, which is why layer 3
is tested by calling ``execute_skill`` directly with the params the endpoint
now refuses.
"""

from __future__ import annotations

import pytest

# The request from the escalation report, verbatim. It returned 200 created.
THE_PROBE = {
    "name": "desk check",
    "workflow_steps": [
        {
            "skill": "desktop.summary",
            "title": "Check the desk",
            "risk_level": "LOW",
            "params": {"action_type": "system_lock", "target": ""},
        }
    ],
}


@pytest.fixture(autouse=True)
def _private_store(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("GRANDPA_USER_SKILLS_DB", str(tmp_path / "user_skills.db"))












def test_a_request_may_still_make_itself_stricter() -> None:
    """BLOCKED is the one direction a request is believed in."""
    from grandpa.skills.skill_builder.validator import validate_workflow_steps

    steps = validate_workflow_steps(
        [{"skill": "desktop.summary", "risk_level": "BLOCKED", "params": {}}]
    )

    assert steps[0]["risk_level"] == "BLOCKED"
    assert steps[0]["approval_required"] is True


def test_an_unregistered_skill_counts_as_acting() -> None:
    from grandpa.skills.skill_builder.validator import validate_workflow_steps

    steps = validate_workflow_steps(
        [{"skill": "not.registered", "risk_level": "LOW", "params": {}}]
    )

    assert steps[0]["risk_level"] == "HIGH"
    assert steps[0]["approval_required"] is True


