"""Run a :class:`~grandpa.backend.workflow.routine.Routine`, one step at a time.

Every step is a catalogued action and goes through the action layer's
executor, which validates it, asks for confirmation when the catalogue says
so, and writes the audit entry. The runner only adds what a routine needs
around that: ``when`` conditions, ``{{ }}`` templates, retries, a timeout and
a dry run.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from grandpa.backend.workflow.routine import Routine, Step

# A failure with one of these codes would fail the same way again (or would
# ask the person a second time), so the step is not retried.
_NOT_RETRIED = frozenset(
    {
        "unknown_action",
        "invalid_parameters",
        "confirmation_required",
        "confirmation_declined",
        "blocked",
        "implementation_unavailable",
        "timeout",
    }
)

ConfirmCallback = Callable[..., bool]


@dataclass(slots=True)
class StepOutcome:
    """What happened to one step."""

    node_id: str
    success: bool = True
    output: str = ""
    duration_seconds: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RoutineOutcome:
    """What happened to the whole routine."""

    workflow_name: str = ""
    success: bool = True
    steps: List[StepOutcome] = field(default_factory=list)
    final_output: str = ""
    total_duration_seconds: float = 0.0


class RoutineRunner:
    """Runs a routine's steps in order and stops at the first failure
    (unless that step has ``continue_on_error``)."""

    def run(
        self,
        routine: Routine,
        *,
        variables: Optional[Dict[str, Any]] = None,
        dry_run: bool = False,
        confirm_callback: Optional[ConfirmCallback] = None,
    ) -> RoutineOutcome:
        """Run ``routine``.

        ``variables`` override the file's ``vars``. ``dry_run`` describes each
        step without doing anything. ``confirm_callback`` is passed to the
        executor for steps that need confirmation; without one those steps are
        refused -- a routine never says yes on the person's behalf.
        """
        started = time.monotonic()
        _announce("workflow_start", {"workflow": routine.name, "dry_run": dry_run})
        state: Dict[str, Any] = {
            "vars": {**routine.variables, **(variables or {})},
            "steps": {},
        }
        outcomes: List[StepOutcome] = []
        ok = True

        for step in routine.steps:
            t0 = time.monotonic()
            outcome = self._run_step(step, state, dry_run, confirm_callback)
            outcome.duration_seconds = time.monotonic() - t0
            outcomes.append(outcome)
            if not outcome.success and not step.continue_on_error:
                ok = False
                break

        outcome = RoutineOutcome(
            workflow_name=routine.name,
            success=ok,
            steps=outcomes,
            final_output=outcomes[-1].output if outcomes else "",
            total_duration_seconds=time.monotonic() - started,
        )
        _announce(
            "workflow_end",
            {
                "workflow": routine.name,
                "success": ok,
                "dry_run": dry_run,
                "duration": outcome.total_duration_seconds,
            },
        )
        return outcome

    # -- one step -----------------------------------------------------------

    def _run_step(
        self,
        step: Step,
        state: Dict[str, Any],
        dry_run: bool,
        confirm_callback: Optional[ConfirmCallback],
    ) -> StepOutcome:
        from grandpa.backend.action_layer.catalogue import get as catalogue_get
        from grandpa.backend.workflow.expressions import (
            ExpressionError,
            evaluate_condition,
            render,
        )

        steps: Dict[str, Any] = state["steps"]
        meta: Dict[str, Any] = {"action": step.action}

        if step.when:
            if dry_run and "steps." in step.when:
                meta["when"] = f"decided at run time: {step.when}"
            else:
                try:
                    go = evaluate_condition(step.when, state)
                except ExpressionError as exc:
                    return _note(step, steps, False, f"Cannot read 'when': {exc}", meta)
                if not go:
                    meta["skipped"] = True
                    return _note(
                        step, steps, True, f"Skipped: {step.when} is false.", meta
                    )

        params = render(step.params, state)
        meta["params"] = params

        try:
            spec = catalogue_get(step.action)
        except KeyError:
            return _note(
                step, steps, False, f"No catalogued action {step.action!r}.", meta
            )
        meta["risk"] = spec.risk.value
        meta["needs_confirmation"] = spec.requires_confirmation

        if dry_run:
            meta["dry_run"] = True
            shown = f" {params}" if params else ""
            ask = " (will ask you first)" if spec.requires_confirmation else ""
            return _note(
                step, steps, True, f"Would run {step.action}{shown}{ask}", meta
            )

        result: Any = None
        for attempt in range(1, step.retries + 2):
            result = _call_with_limit(step, spec, params, confirm_callback)
            meta["attempts"] = attempt
            if result.success or (result.error or "") in _NOT_RETRIED:
                break
            if attempt <= step.retries and step.retry_delay_seconds:
                time.sleep(step.retry_delay_seconds)

        meta["error"] = result.error
        meta["data"] = dict(result.data)
        return _note(
            step,
            steps,
            bool(result.success),
            result.message or (result.error or ""),
            meta,
        )


def _announce(name: str, data: Dict[str, Any]) -> None:
    """Tell plugins a routine started or ended; a listener's error never
    stops the routine."""
    try:
        from grandpa.core.events import EventType, get_event_bus

        get_event_bus().publish(EventType(name), data)
    except Exception:  # noqa: BLE001
        pass


def _note(
    step: Step, steps: Dict[str, Any], ok: bool, message: str, meta: Dict[str, Any]
) -> StepOutcome:
    """Remember the step for later ``steps.<id>`` references and wrap it up."""
    steps[step.id] = {
        "ok": ok,
        "message": message,
        "data": meta.get("data", {}),
        "skipped": bool(meta.get("skipped")),
    }
    return StepOutcome(node_id=step.id, success=ok, output=message, metadata=meta)


def _call_with_limit(
    step: Step,
    spec: Any,
    params: Dict[str, Any],
    confirm_callback: Optional[ConfirmCallback],
) -> Any:
    """Run the action on a worker thread and stop waiting after
    ``step.timeout_seconds``. Time spent on a confirmation prompt is not
    counted. A timed-out step is not retried: the abandoned call may still
    finish on its own."""
    from grandpa.backend.action_layer import executor
    from grandpa.backend.action_layer.model import ActionRequest, ActionResult, Origin

    prompting = threading.Event()
    prompt_time = [0.0]

    def confirm(*args: Any) -> bool:
        prompting.set()
        t0 = time.monotonic()
        try:
            return bool(confirm_callback(*args))  # type: ignore[misc]
        finally:
            prompt_time[0] += time.monotonic() - t0
            prompting.clear()

    request = ActionRequest(
        action=step.action,
        parameters=params,
        origin=Origin.SKILL,
        risk=spec.risk,
        requires_confirmation=spec.requires_confirmation,
    )
    box: Dict[str, Any] = {}

    def work() -> None:
        try:
            box["result"] = executor.execute(
                request, confirm if confirm_callback is not None else None
            )
        except Exception as exc:  # pragma: no cover - execute does not raise
            box["result"] = ActionResult.failed("execution_failed", message=str(exc))

    worker = threading.Thread(
        target=work, name=f"grandpa-routine-{step.id}", daemon=True
    )
    began = time.monotonic()
    worker.start()
    while worker.is_alive():
        worker.join(0.05)
        if prompting.is_set():
            continue
        if time.monotonic() - began - prompt_time[0] > step.timeout_seconds:
            return ActionResult.failed(
                "timeout",
                message=f"{step.action} did not finish within {step.timeout_seconds:g} seconds.",
            )
    return box["result"]


__all__ = ["RoutineOutcome", "RoutineRunner", "StepOutcome"]
