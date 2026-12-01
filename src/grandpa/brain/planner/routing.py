"""Session-owned chat and voice bridge for deterministic multi-step goals."""

from __future__ import annotations

from grandpa.brain.planner.decomposer import DeterministicDecomposer, normalize_goal
from grandpa.brain.planner.executive import ExecutivePlanner
from grandpa.brain.planner.formatter import format_plan
from grandpa.brain.planner.models import Goal, PlannerLimits, PlanStatus

_PLANNERS: dict[str, ExecutivePlanner] = {}


def handle_executive_goal(
    text: str,
    *,
    automation_service=None,
    source: str = "chat",
) -> str | None:
    session_id = f"{source}:{id(automation_service)}"
    planner = _PLANNERS.get(session_id)
    current = planner.current() if planner is not None else None
    if current is not None and current.status == PlanStatus.WAITING_FOR_CONFIRMATION:
        from grandpa.platform.core.consent import read_consent

        answer = read_consent(text)
        if answer == "yes":
            return planner.resume(confirmed=True).message
        if answer == "no":
            return planner.cancel().message
        # Not an answer: a new request. The waiting plan is dropped (it must
        # never trap the conversation) and the new words are handled below.
        planner.cancel()
        current = None
    if current is not None and current.status == PlanStatus.WAITING_FOR_CLARIFICATION:
        return planner.clarify(text).message
    steps = DeterministicDecomposer().decompose(
        Goal(text, normalize_goal(text), session_id), PlannerLimits()
    )
    if steps is None or len(steps) < 2:
        return None
    if planner is None:
        planner = ExecutivePlanner(
            session_id=session_id,
            executor=_executor(session_id, automation_service),
        )
        _PLANNERS[session_id] = planner
    result = planner.execute(text)
    if result.status in {"confirmation_required", "clarification_required"}:
        return f"Planning your task.\n{format_plan(result.plan)}\n\n{result.message}"
    return result.message


def clear_planner_sessions() -> None:
    _PLANNERS.clear()


def _executor(session_id: str, automation_service):
    from grandpa.brain.planner.executor import PlannerStepExecutor

    return PlannerStepExecutor(
        session_id=session_id,
        automation_service=automation_service,
    )


__all__ = ["clear_planner_sessions", "handle_executive_goal"]
