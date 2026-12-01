from __future__ import annotations

from grandpa.brain.agents.loop_guard import LoopGuard, LoopGuardConfig

CALL = ("search", '{"q": "test"}')


def _guard(warn_before_block: bool) -> LoopGuard:
    return LoopGuard(
        LoopGuardConfig(
            enabled=True,
            max_identical_calls=2,
            warn_before_block=warn_before_block,
        )
    )


def test_calls_within_the_limit_pass():
    guard = _guard(warn_before_block=True)
    for _ in range(2):
        verdict = guard.check_call(*CALL)
        assert not verdict.blocked and not verdict.warned


def test_warn_before_block_first_cycle_warns():
    guard = _guard(warn_before_block=True)
    guard.check_call(*CALL)
    guard.check_call(*CALL)
    third = guard.check_call(*CALL)
    assert third.warned and not third.blocked


def test_warn_before_block_second_cycle_blocks():
    guard = _guard(warn_before_block=True)
    for _ in range(3):
        guard.check_call(*CALL)
    fourth = guard.check_call(*CALL)
    assert fourth.blocked and not fourth.warned


def test_default_behavior_blocks_without_a_warning():
    guard = _guard(warn_before_block=False)
    guard.check_call(*CALL)
    guard.check_call(*CALL)
    third = guard.check_call(*CALL)
    assert third.blocked and not third.warned
