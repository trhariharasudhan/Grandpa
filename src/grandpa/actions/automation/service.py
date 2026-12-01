"""Public Screen Automation V2 facade shared by CLI, chat, and voice."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from grandpa.actions.automation.executor import AutomationExecutor
from grandpa.actions.automation.models import AutomationAction, AutomationResult
from grandpa.actions.automation.planner import AutomationPlanner
from grandpa.actions.automation.windows import (
    DialogIdentity,
    WindowIdentity,
    WindowTargetController,
)

logger = logging.getLogger(__name__)

#: Input kinds a caller with ``allow_input=False`` hands to the action layer
#: instead of refusing.
#:
#: These are the kinds the layer can obtain consent for without an inline
#: channel -- against a focus witness, a spoken read-back and a next-turn yes.
#: The set must agree with what ``natural_actions._PREFIXED`` actually maps to a
#: catalogued synthetic action; a kind listed here with no mapping would fall
#: through to the model and come back as a conversational non-answer, which is
#: worse than an honest refusal. ``test_v2_yields_exactly_what_the_layer_routes``
#: pins the two together so they cannot drift.
#:
#: Everything else -- clicks, scrolls, drags, hotkeys -- is still refused here,
#: because nothing downstream can ask about it.
YIELDS_TO_THE_LAYER = frozenset({"type"})


class ScreenAutomationService:
    def __init__(
        self,
        *,
        planner: AutomationPlanner | None = None,
        executor: AutomationExecutor | None = None,
        window_targets: WindowTargetController | None = None,
        allow_input: bool = True,
        confirm: Callable[[str, str], bool] | None = None,
    ) -> None:
        # How this service asks, at the moment it is about to act. There is no
        # store of pending confirmations any more: a question kept for a later
        # yes is consent for a desktop that has moved on, and for keys and mouse
        # the window holding focus may not even be the same one.
        self.confirm = confirm
        # False for a caller that has no way to consent to synthetic input --
        # voice. Its only question is the next utterance, and nothing that
        # answers it may type, click or scroll. Refused in _execute, which every
        # path that actuates goes through, whichever gate would otherwise have
        # asked, and whether or not that gate asks at all.
        self.allow_input = allow_input
        self.planner = planner or AutomationPlanner()
        self.executor = executor or AutomationExecutor()
        self.window_targets = window_targets or WindowTargetController()
        self._target_window: WindowIdentity | None = None
        self._window_choices: tuple[WindowIdentity, ...] = ()
        self._choice_action: AutomationAction | None = None
        self._pending_dialog: tuple[WindowIdentity, DialogIdentity] | None = None

    @property
    def has_pending_confirmation(self) -> bool:
        """Always False: nothing is held here waiting for a later yes."""
        return False

    @property
    def has_pending_window_choice(self) -> bool:
        return bool(self._window_choices)

    @property
    def has_pending_dialog(self) -> bool:
        return self._pending_dialog is not None

    @property
    def target_window(self) -> WindowIdentity | None:
        return self._target_window

    def clear_target(self) -> None:
        self._target_window = None

    def pin_target(self, window: WindowIdentity) -> None:
        """Pin a target identity produced by another verified local service."""

        self._target_window = window

    def handle(
        self,
        text: str,
        *,
        dry_run: bool = False,
        target_window: str | None = None,
    ) -> AutomationResult:
        decision = str(text).strip().casefold()
        dialog_result = self._handle_dialog_response(decision)
        if dialog_result is not None:
            return dialog_result
        choice = self._handle_window_choice(text, dry_run=dry_run)
        if choice is not None:
            return choice
        action = self.planner.parse(text)
        if action is None:
            return AutomationResult("no_match", "")
        verification = None
        used_pinned_target = False
        if target_window:
            action = replace(action, args={**action.args, "window": target_window})
        if action.kind == "focus":
            return self._focus_target(action, dry_run=dry_run)
        if action.kind == "close":
            return self._prepare_close(action, dry_run=dry_run)
        if _needs_verified_target(action):
            explicit_target = str(action.args.get("window") or "").strip()
            target: str | WindowIdentity | None = explicit_target or None
            if target is None and self._target_window is not None:
                target = self._target_window
                used_pinned_target = True
            if target is None:
                if dry_run:
                    return self._execute(action, dry_run=True)
                return AutomationResult(
                    "blocked",
                    "This input action needs a target window. Use --window or focus a target in the current session.\n"
                    "No input was sent.",
                    action,
                )
            target_label = (
                target.label if isinstance(target, WindowIdentity) else target
            )
            action = replace(action, args={**action.args, "window": target_label})
            verification = self.window_targets.focus_and_verify(target, dry_run=dry_run)
            if not verification.ok:
                status = "target_lost" if used_pinned_target else "blocked"
                if used_pinned_target:
                    self.clear_target()
                return AutomationResult(status, verification.message, action)
            self._target_window = verification.expected
        if action.kind == "scroll_until":
            return self._scroll_until(action, dry_run=dry_run)
        if action.requires_confirmation and not dry_run:
            preview = self._preview(action)
            if preview is not None:
                if verification_message := _verification_message(verification):
                    return replace(
                        preview, message=f"{verification_message}\n{preview.message}"
                    )
                return preview
            reason = action.confirmation_reason or "This action can change the desktop."
            prefix = _verification_message(verification)
            message = f"{reason} Do you want me to continue?"
            if prefix:
                message = f"{prefix}\n{message}"
            refused = self._ask(action, message)
            if refused is not None:
                return refused
            return self._perform_confirmed(action)
        result = self._execute(action, dry_run=dry_run)
        result = self._verify_after_input(action, result, dry_run=dry_run)
        if verification_message := _verification_message(verification):
            return replace(result, message=f"{verification_message}\n{result.message}")
        return result

    def _scroll_until(
        self, action: AutomationAction, *, dry_run: bool
    ) -> AutomationResult:
        if dry_run:
            return AutomationResult(
                "handled",
                f'Would scroll until "{action.target}" appears.',
                action,
                data={"dry_run": True},
            )
        attempts = max(1, min(12, int(action.args.get("max_attempts", 6))))
        # Asked once for the whole scroll, not once per step: this is one
        # instruction ("scroll until Submit appears") and a prompt per notch
        # would be a prompt nobody reads.
        refused = self._ask(
            action,
            f'I will scroll until "{action.target}" appears, up to '
            f"{attempts} times. Do you want me to continue?",
        )
        if refused is not None:
            return refused
        for attempt in range(attempts + 1):
            matches = self.executor.locator.locate(action.target, limit=2)
            if matches:
                return AutomationResult(
                    "handled",
                    f'Found "{matches[0].text}" after {attempt} scroll step(s).',
                    action,
                    matches[0],
                    data={"scroll_steps": attempt, "verified": True},
                )
            if attempt == attempts:
                break
            step = AutomationAction(
                "scroll",
                str(action.args.get("direction") or "down"),
                {
                    "amount": int(action.args.get("amount", -5)),
                    "window": action.args.get("window"),
                },
            )
            result = self._execute(step, consented=True)
            if result.status != "handled":
                return replace(
                    result,
                    action=action,
                    message="Scrolling stopped before the target was found. "
                    + result.message,
                )
            if self._target_window is not None:
                verify = self.window_targets.verify_foreground(self._target_window)
                if not verify.ok:
                    self.clear_target()
                    return AutomationResult(
                        "target_lost",
                        verify.message,
                        action,
                        data={"scroll_steps": attempt + 1},
                    )
        return AutomationResult(
            "not_found",
            f'I did not find "{action.target}" after {attempts} scroll steps.',
            action,
            data={"scroll_steps": attempts, "verified": True},
        )

    def _ask(self, action: AutomationAction, message: str) -> AutomationResult | None:
        """Ask the caller now. None means yes; a result means it stops here."""
        if self.confirm is None:
            return AutomationResult(
                "blocked",
                f"{message}\nI have no way to ask you here, so I did not do it.",
                action,
            )
        if not self.confirm(message, "requires_confirmation"):
            return AutomationResult("handled", "Automation action cancelled.", action)
        return None

    def _perform_confirmed(self, action: AutomationAction) -> AutomationResult:
        """Do what was just consented to, in the turn it was asked for."""
        action = replace(action, requires_confirmation=False)
        if action.kind == "overwrite_dialog":
            window = action.args.get("window_identity")
            dialog = action.args.get("dialog_identity")
            path = str(action.args.get("path") or "")
            if not isinstance(window, WindowIdentity) or not isinstance(
                dialog, DialogIdentity
            ):
                return AutomationResult(
                    "target_lost",
                    "The verified overwrite dialog is no longer available.",
                    action,
                )
            result = self.window_targets.respond_to_dialog(window, dialog, "overwrite")
            return self._save_as_result(window, dialog, path, result)
        if action.kind == "save_as_overwrite":
            window = action.args.get("window_identity")
            dialog = action.args.get("dialog_identity")
            path = str(action.args.get("path") or "")
            if not isinstance(window, WindowIdentity) or not isinstance(
                dialog, DialogIdentity
            ):
                return AutomationResult(
                    "target_lost",
                    "The verified Save As dialog is no longer available.",
                    action,
                )
            result = self.window_targets.save_as_and_verify(
                window,
                dialog,
                path,
                allow_overwrite=True,
            )
            return self._save_as_result(window, dialog, path, result)
        if action.kind == "close":
            window = action.args.get("window_identity")
            if not isinstance(window, WindowIdentity):
                return AutomationResult(
                    "target_lost",
                    "The selected window is no longer available. Nothing was closed.",
                    action,
                )
            verification = self.window_targets.close_and_verify(window)
            close_status = str(getattr(verification, "status", ""))
            dialog = getattr(verification, "dialog", None)
            if close_status == "dialog_pending" and isinstance(dialog, DialogIdentity):
                self._pending_dialog = (window, dialog)
                return AutomationResult(
                    "dialog_pending",
                    "Notepad has unsaved changes. Save, don't save, or cancel?",
                    action,
                    data=_dialog_data(window, dialog),
                )
            if verification.ok:
                if self._target_window and self._target_window.handle == window.handle:
                    self.clear_target()
                return AutomationResult(
                    "handled",
                    verification.message,
                    action,
                    data={
                        "verified": True,
                        "window_handle": window.handle,
                        "process_id": window.process_id,
                    },
                )
            if close_status == "target_lost":
                self.clear_target()
                return AutomationResult(
                    "target_lost",
                    verification.message,
                    action,
                    data={**_window_data(window), "verified": False},
                )
            return AutomationResult(
                "failed",
                verification.message,
                action,
                data={
                    "verified": False,
                    "window_handle": window.handle,
                    "process_id": window.process_id,
                },
            )
        if _needs_verified_target(action):
            target = str(action.args.get("window") or "").strip()
            verification = self.window_targets.focus_and_verify(target)
            if not verification.ok:
                return AutomationResult("blocked", verification.message, action)
            self._target_window = verification.expected
            result = self._execute(action, consented=True)
            return replace(result, message=f"{verification.message}\n{result.message}")
        return self._execute(action, consented=True)

    def _preview(self, action: AutomationAction) -> AutomationResult | None:
        if (
            action.kind
            not in {
                "click",
                "double_click",
                "right_click",
                "middle_click",
            }
            or not action.target
        ):
            return None
        located = self.executor.execute(AutomationAction("highlight", action.target))
        if located.status != "handled":
            return AutomationResult(
                located.status,
                located.message,
                action,
                located.element,
                data=located.data,
            )
        matches = list(located.data.get("matches", []))
        if (
            len(matches) > 1
            and abs(
                float(matches[0].get("confidence", 0))
                - float(matches[1].get("confidence", 0))
            )
            < 0.05
        ):
            return AutomationResult(
                "ambiguous",
                f'I found multiple possible matches for "{action.target}". Please be more specific.',
                action,
                data=located.data,
            )
        element = located.element
        label = _quoted_label(element.text if element is not None else action.target)
        refused = self._ask(action, f'I found "{label}". Do you want me to click it?')
        if refused is not None:
            return refused
        return replace(
            self._perform_confirmed(action), element=element, data=located.data
        )

    def _focus_target(
        self, action: AutomationAction, *, dry_run: bool = False
    ) -> AutomationResult:
        verification = self.window_targets.focus_and_verify(
            action.target, dry_run=dry_run
        )
        if not verification.ok:
            if verification.candidates:
                return self._ambiguity_result(action, verification.candidates)
            return AutomationResult("blocked", verification.message, action)
        self._clear_window_choices()
        self._target_window = verification.expected
        message = (
            verification.message
            if dry_run
            else f"Focused and pinned target: {action.target}."
        )
        return AutomationResult(
            "handled", message, action, data={"window": action.target}
        )

    def _prepare_close(
        self,
        action: AutomationAction,
        *,
        dry_run: bool = False,
        selected: WindowIdentity | None = None,
    ) -> AutomationResult:
        window = selected
        if window is None and self._target_matches(action.target):
            window = self._target_window
        if window is None:
            verification = self.window_targets.focus_and_verify(
                action.target, dry_run=True
            )
            if not verification.ok:
                if verification.candidates:
                    return self._ambiguity_result(action, verification.candidates)
                return AutomationResult("blocked", verification.message, action)
            window = verification.expected
        if window is None:
            return AutomationResult(
                "not_found",
                f"I could not find an open {action.target.title()} window.",
                action,
            )
        self._target_window = window
        self._clear_window_choices()
        prepared = replace(
            action,
            args={**action.args, "window_identity": window},
            requires_confirmation=True,
            confirmation_reason="Closing a window may discard unsaved work.",
        )
        if dry_run:
            verification = self.window_targets.close_and_verify(window, dry_run=True)
            return AutomationResult(
                "needs_confirmation",
                verification.message,
                prepared,
                data=_window_data(window),
            )
        refused = self._ask(
            prepared, f"Close {window.title}? Unsaved work may be lost."
        )
        if refused is not None:
            return refused
        return self._perform_confirmed(prepared)

    def _handle_dialog_response(self, decision: str) -> AutomationResult | None:
        if self._pending_dialog is None:
            return None
        window, dialog = self._pending_dialog
        if dialog.kind == "save_as" and decision not in {"cancel"}:
            return self._handle_save_as_path(window, dialog, decision)
        aliases = {
            "save": "save",
            "save changes": "save",
            "don't save": "discard",
            "dont save": "discard",
            "discard": "discard",
            "discard changes": "discard",
            "close without saving": "discard",
            "cancel": "cancel",
        }
        choice = aliases.get(decision)
        if choice is None:
            return None
        result = self.window_targets.respond_to_dialog(window, dialog, choice)
        status = str(getattr(result, "status", "failed"))
        next_dialog = getattr(result, "dialog", None)
        if status == "save_as_pending" and isinstance(next_dialog, DialogIdentity):
            self._pending_dialog = (window, next_dialog)
            return AutomationResult(
                "dialog_pending",
                "A Save As dialog is open. What filename or path should I use?",
                AutomationAction("close", window.target),
                data=_dialog_data(window, next_dialog),
            )
        if status == "closed":
            self._pending_dialog = None
            self.clear_target()
            return AutomationResult(
                "handled",
                result.message,
                AutomationAction("close", window.target),
                data={
                    **_window_data(window),
                    "verified": True,
                    "dialog_action": choice,
                },
            )
        if status == "cancelled":
            self._pending_dialog = None
            self._target_window = window
            return AutomationResult(
                "cancelled",
                result.message,
                AutomationAction("close", window.target),
                data={
                    **_window_data(window),
                    "verified": True,
                    "dialog_action": choice,
                },
            )
        self._pending_dialog = None
        return AutomationResult(
            "failed",
            result.message,
            AutomationAction("close", window.target),
            data={
                **_dialog_data(window, dialog),
                "verified": False,
                "dialog_action": choice,
            },
        )

    def _handle_save_as_path(
        self,
        window: WindowIdentity,
        dialog: DialogIdentity,
        value: str,
    ) -> AutomationResult:
        path = _resolve_save_path(value)
        if path is None:
            return AutomationResult(
                "dialog_pending",
                "Please provide a filename or path, or say cancel.",
                data=_dialog_data(window, dialog),
            )
        try:
            from grandpa.actions.pc_control import _is_protected_path

            protected = _is_protected_path(path)
        except Exception:
            protected = False
        if protected or not path.parent.exists() or not path.parent.is_dir():
            return AutomationResult(
                "blocked",
                "That save location is unavailable or protected. Choose another path.",
                data=_dialog_data(window, dialog),
            )
        if path.exists():
            action = AutomationAction(
                "save_as_overwrite",
                str(path),
                {
                    "window_identity": window,
                    "dialog_identity": dialog,
                    "path": str(path),
                },
                True,
                "The selected file already exists.",
            )
            refused = self._ask(action, f"{path} already exists. Overwrite it?")
            if refused is not None:
                return refused
            return self._perform_confirmed(action)
        result = self.window_targets.save_as_and_verify(
            window,
            dialog,
            str(path),
        )
        return self._save_as_result(window, dialog, str(path), result)

    def _save_as_result(
        self,
        window: WindowIdentity,
        dialog: DialogIdentity,
        path: str,
        result: object,
    ) -> AutomationResult:
        status = str(getattr(result, "status", "failed"))
        next_dialog = getattr(result, "dialog", None)
        if status == "closed":
            self._pending_dialog = None
            self.clear_target()
            return AutomationResult(
                "handled",
                str(getattr(result, "message", "Saved and closed Notepad.")),
                AutomationAction("close", window.target),
                data={
                    **_window_data(window),
                    "verified": True,
                    "saved_path": path,
                },
            )
        if status == "overwrite_pending" and isinstance(next_dialog, DialogIdentity):
            self._pending_dialog = (window, next_dialog)
            action = AutomationAction(
                "overwrite_dialog",
                path,
                {
                    "window_identity": window,
                    "dialog_identity": next_dialog,
                    "path": path,
                },
                True,
                "The selected file already exists.",
            )
            refused = self._ask(
                action,
                str(getattr(result, "message", "Overwrite the existing file?")),
            )
            if refused is not None:
                return refused
            return self._perform_confirmed(action)
        self._pending_dialog = None
        return AutomationResult(
            "failed",
            str(
                getattr(result, "message", "The Save As action could not be verified.")
            ),
            AutomationAction("close", window.target),
            data={
                **_dialog_data(window, dialog),
                "verified": False,
                "saved_path": path,
            },
        )

    def _ambiguity_result(
        self,
        action: AutomationAction,
        candidates: tuple[WindowIdentity, ...],
    ) -> AutomationResult:
        self._window_choices = candidates
        self._choice_action = action
        lines = [
            f"{index}. {window.title}"
            for index, window in enumerate(candidates, start=1)
        ]
        return AutomationResult(
            "ambiguous",
            "I found multiple matching windows. Which one?\n" + "\n".join(lines),
            action,
            data={"window_choices": [_window_data(item) for item in candidates]},
        )

    def _handle_window_choice(
        self, text: str, *, dry_run: bool
    ) -> AutomationResult | None:
        if not self._window_choices or self._choice_action is None:
            return None
        command = " ".join(str(text).casefold().split())
        index = _choice_index(command)
        selected = None
        if index is not None:
            if index < 0 or index >= len(self._window_choices):
                return self._ambiguity_result(self._choice_action, self._window_choices)
            selected = self._window_choices[index]
        else:
            candidate_text = re.sub(
                r"^(?:choose|select|focus)(?: option)?\s+", "", command
            )
            exact = [
                item
                for item in self._window_choices
                if _normalize_window_title(item.title)
                == _normalize_window_title(candidate_text)
            ]
            if len(exact) == 1:
                selected = exact[0]
        if selected is None:
            return None
        action = self._choice_action
        self._clear_window_choices()
        if action.kind == "close":
            return self._prepare_close(action, dry_run=dry_run, selected=selected)
        verification = self.window_targets.focus_and_verify(selected, dry_run=dry_run)
        if not verification.ok:
            return AutomationResult("target_lost", verification.message, action)
        self._target_window = verification.expected or selected
        return AutomationResult(
            "handled",
            f"Focused option {index + 1 if index is not None else ''}: {selected.title}.".replace(
                "option : ", ""
            ),
            action,
            data=_window_data(selected),
        )

    def _target_matches(self, target: str) -> bool:
        if self._target_window is None:
            return False
        wanted = " ".join(target.casefold().split())
        values = {
            " ".join(self._target_window.target.casefold().split()),
            " ".join(self._target_window.title.casefold().split()),
        }
        return wanted in values or any(wanted and wanted in value for value in values)

    def _clear_window_choices(self) -> None:
        self._window_choices = ()
        self._choice_action = None

    def _execute(
        self,
        action: AutomationAction,
        *,
        dry_run: bool = False,
        consented: bool = False,
    ) -> AutomationResult:
        from grandpa.actions.automation.executor import INPUT_KINDS

        if not self.allow_input and action.kind in INPUT_KINDS:
            if action.kind in YIELDS_TO_THE_LAYER:
                # Not refused -- handed on. A caller with allow_input=False has no
                # inline channel to ask through, which is why this flag exists;
                # but the action layer can now consent to this particular kind
                # without one, against a focus witness, a spoken read-back and a
                # next-turn yes (grandpa.actions.desktop.focus_witness). Refusing here
                # would keep the only mechanism that *can* ask from being reached.
                #
                # "no_match" is what the pipeline reads as "not mine, pass it on"
                # (automation.models.AutomationResult.should_fallback), so the
                # voice route falls through to handle_local_action.
                #
                # The flag itself stays False. The alternative -- making it
                # conditional -- would put two consent mechanisms on one phrase,
                # V2's inline prompt and the layer's deferred one, and this
                # project has spent five tranches collapsing to one.
                logger.info(
                    "screen_automation yielding input action=%s to the action layer",
                    action.kind,
                )
                return AutomationResult("no_match", "", action)
            logger.warning("screen_automation refused input action=%s", action.kind)
            return AutomationResult(
                "blocked",
                "I can't type, click or scroll from here. No input was sent.",
                action,
            )
        if action.kind in INPUT_KINDS and not dry_run and not consented:
            # Every input action asks, whatever the planner flagged. It marks
            # some kinds and not others -- typing was not one -- and what used to
            # catch the rest was pc_control's approval code, which is consent
            # from minutes ago and so no longer accepts input at all.
            refused = self._ask(
                action, f"{_input_sentence(action)} Do you want me to continue?"
            )
            if refused is not None:
                return refused
        result = self.executor.execute(action, dry_run=dry_run)
        point = result.element.bounds.center if result.element is not None else None
        x = point.x if point is not None else action.args.get("x")
        y = point.y if point is not None else action.args.get("y")
        logger.info(
            "screen_automation action=%s target=%s coordinates=%s,%s window=%s status=%s duration_ms=%s",
            action.kind,
            "[redacted]"
            if action.kind == "type" or action.sensitive
            else action.target,
            x,
            y,
            result.data.get("window", ""),
            result.status,
            result.data.get("duration_ms", 0),
        )
        return result

    def _verify_after_input(
        self,
        action: AutomationAction,
        result: AutomationResult,
        *,
        dry_run: bool,
    ) -> AutomationResult:
        if (
            dry_run
            or result.status != "handled"
            or not _needs_verified_target(action)
            or self._target_window is None
        ):
            return result
        verify = getattr(self.window_targets, "verify_foreground", None)
        if not callable(verify):
            return result
        verification = verify(self._target_window)
        if verification.ok:
            return replace(
                result,
                data={
                    **result.data,
                    "verified": True,
                    "window_handle": self._target_window.handle,
                    "process_id": self._target_window.process_id,
                },
            )
        self.clear_target()
        return replace(
            result,
            status="target_lost",
            message=(
                f"{verification.message} The action may have partially completed, "
                "so I stopped the automation session before sending more input."
            ),
            data={**result.data, "verified": False},
        )


_SERVICE: ScreenAutomationService | None = None


def get_automation_service(
    *, confirm: Callable[[str, str], bool] | None = None
) -> ScreenAutomationService:
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = ScreenAutomationService(confirm=confirm)
    elif confirm is not None and _SERVICE.confirm is None:
        _SERVICE.confirm = confirm
    return _SERVICE


def handle_automation_command(
    text: str,
    *,
    dry_run: bool = False,
    service: ScreenAutomationService | None = None,
    target_window: str | None = None,
) -> AutomationResult:
    return (service or get_automation_service()).handle(
        text, dry_run=dry_run, target_window=target_window
    )


def _needs_verified_target(action: AutomationAction) -> bool:
    return action.kind in {
        "type",
        "paste",
        "press",
        "click",
        "double_click",
        "right_click",
        "middle_click",
        "drag",
        "scroll",
        "scroll_until",
    }


def _input_sentence(action: AutomationAction) -> str:
    """What the action will do, for the prompt the caller shows."""
    if action.kind == "type":
        return f'I will type "{action.args.get("text", action.target)}".'
    if action.kind == "press":
        keys = "+".join(str(key) for key in action.args.get("keys", []) or [])
        return f"I will press {keys or action.target}."
    if action.kind == "paste":
        return "I will paste the clipboard."
    return f"I will {action.kind.replace('_', ' ')} {action.target}".strip() + "."


def _verification_message(verification: object) -> str:
    return str(getattr(verification, "message", ""))


def _quoted_label(value: str) -> str:
    return str(value).strip().strip("\"'")


def _window_data(window: WindowIdentity) -> dict[str, object]:
    data: dict[str, object] = {
        "title": window.title,
        "hwnd": window.handle,
        "pid": window.process_id,
    }
    if window.document_id:
        data["document_id"] = window.document_id
        data["document_title"] = window.document_title
    return data


def _dialog_data(window: WindowIdentity, dialog: DialogIdentity) -> dict[str, object]:
    return {
        **_window_data(window),
        "dialog": {
            "title": dialog.title,
            "kind": dialog.kind,
            "hwnd": dialog.handle,
            "pid": dialog.process_id,
            "owner_hwnd": dialog.owner_handle,
        },
    }


def _choice_index(command: str) -> int | None:
    match = re.fullmatch(
        r"(?:choose|select)(?: the)? (first|second|third|fourth|\d+)(?: one)?"
        r"|focus option (one|two|three|four|\d+)",
        command,
    )
    if not match:
        return None
    value = next(part for part in match.groups() if part is not None)
    words = {
        "first": 1,
        "one": 1,
        "second": 2,
        "two": 2,
        "third": 3,
        "three": 3,
        "fourth": 4,
        "four": 4,
    }
    number = words.get(value, int(value) if value.isdigit() else 0)
    return number - 1


def _normalize_window_title(value: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", value.casefold()).split())


def _resolve_save_path(value: str) -> Path | None:
    cleaned = re.sub(r"^(?:save as|save to)\s+", "", value.strip(), flags=re.I)
    cleaned = cleaned.strip().strip('"')
    if not cleaned:
        return None
    candidate = Path(cleaned).expanduser()
    if not candidate.is_absolute():
        candidate = Path.home() / "Documents" / candidate
    try:
        return candidate.resolve(strict=False)
    except (OSError, RuntimeError):
        return None


__all__ = [
    "ScreenAutomationService",
    "get_automation_service",
    "handle_automation_command",
]
