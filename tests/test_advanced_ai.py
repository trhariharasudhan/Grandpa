from __future__ import annotations

from grandpa.brain.advanced_ai import build_plan, choose_model, classify_task
from grandpa.platform.core.types import Message


class FakeEngine:
    engine_id = "fake"

    def __init__(self):
        self.calls: list[str] = []

    def list_models(self):
        return ["qwen2.5:3b", "nomic-embed-text:latest", "gpt-5-mini"]

    def health(self):
        return True

    def generate(self, messages: list[Message], *, model: str, **kwargs):
        self.calls.append(model)
        return {
            "content": f"used {model}",
            "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
        }




def test_task_classifier_recognizes_major_capabilities():
    assert classify_task("open chrome") == "pc_control"
    assert classify_task("summarize this webpage") == "browser"
    assert classify_task("what is on my screen") == "screen"
    assert classify_task("remember my project is Grandpa") == "memory"
    assert classify_task("create a morning routine") == "workflow"


def test_choose_model_prefers_available_requested_model():
    decision = choose_model(
        "What is Python?",
        requested_model="qwen2.5:3b",
        available_models=["qwen2.5:3b", "gpt-5-mini"],
        cloud_allowed=True,
    )

    assert decision.selected_model == "qwen2.5:3b"
    assert not decision.fallback_used


def test_choose_model_falls_back_to_local_chat_model():
    decision = choose_model(
        "What is Python?",
        requested_model="missing-model",
        available_models=["nomic-embed-text:latest", "qwen2.5:3b"],
    )

    assert decision.selected_model == "qwen2.5:3b"
    assert decision.fallback_used
    assert decision.engine_hint == "local"


def test_complex_reasoning_remains_local_when_cloud_flag_is_passed():
    decision = choose_model(
        "Analyze this strategy, compare trade-offs, and produce a detailed plan.",
        requested_model="missing-model",
        available_models=["qwen2.5:3b", "gpt-5-mini"],
        cloud_allowed=True,
    )

    assert decision.selected_model == "qwen2.5:3b"
    assert decision.cloud_allowed is False
    assert decision.task_type == "reasoning"


def test_plan_decomposes_browser_workflow():
    plan = build_plan(
        "open YouTube and search for Python tutorials",
        requested_model="qwen2.5:3b",
        available_models=["qwen2.5:3b"],
    )

    assert plan.task_type == "browser"
    assert "browser_control" in plan.tool_order
    assert any(step.risk == "MEDIUM" for step in plan.steps)
    assert plan.self_analysis






