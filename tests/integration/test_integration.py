"""End-to-end integration tests for Phase 3 and Phase 4 components."""

from __future__ import annotations

from unittest.mock import MagicMock

from grandpa.brain.agents._stubs import AgentContext, AgentResult
from grandpa.platform.core.events import EventBus, EventType
from grandpa.platform.core.registry import (
    AgentRegistry,
    RouterPolicyRegistry,
    ToolRegistry,
)
from grandpa.platform.core.types import (
    Conversation,
    Message,
    Role,
    TelemetryRecord,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _register_agents():
    from grandpa.brain.agents.orchestrator import OrchestratorAgent
    from grandpa.brain.agents.simple import SimpleAgent

    if not AgentRegistry.contains("simple"):
        AgentRegistry.register_value("simple", SimpleAgent)
    if not AgentRegistry.contains("orchestrator"):
        AgentRegistry.register_value("orchestrator", OrchestratorAgent)


def _register_tools():
    from grandpa.actions.tools.calculator import CalculatorTool
    from grandpa.actions.tools.think import ThinkTool

    if not ToolRegistry.contains("calculator"):
        ToolRegistry.register_value("calculator", CalculatorTool)
    if not ToolRegistry.contains("think"):
        ToolRegistry.register_value("think", ThinkTool)


def _make_engine(content="Hello from engine"):
    engine = MagicMock()
    engine.engine_id = "mock"
    engine.health.return_value = True
    engine.list_models.return_value = ["test-model"]
    engine.generate.return_value = {
        "content": content,
        "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8},
        "model": "test-model",
        "finish_reason": "stop",
    }
    return engine


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------


class TestSimpleAgentPipeline:
    """End-to-end: SimpleAgent with mocked engine."""

    def test_full_flow(self):
        _register_agents()
        engine = _make_engine("The answer is 42.")
        bus = EventBus(record_history=True)
        agent_cls = AgentRegistry.get("simple")
        agent = agent_cls(engine, "test-model", bus=bus)
        result = agent.run("What is the answer?")

        assert isinstance(result, AgentResult)
        assert result.content == "The answer is 42."
        assert result.turns == 1

        # Verify event chain — INFERENCE_START/END and TELEMETRY_RECORD
        # are now published by InstrumentedEngine, not by agents directly
        event_types = [e.event_type for e in bus.history]
        assert EventType.AGENT_TURN_START in event_types
        assert EventType.AGENT_TURN_END in event_types

    def test_with_context(self):
        _register_agents()
        engine = _make_engine("Contextualized response.")
        agent_cls = AgentRegistry.get("simple")
        agent = agent_cls(engine, "test-model")
        conv = Conversation()
        conv.add(Message(role=Role.SYSTEM, content="You are a helpful assistant."))
        ctx = AgentContext(conversation=conv)
        result = agent.run("Hello", context=ctx)
        assert result.content == "Contextualized response."


class TestOrchestratorWithCalculator:
    """End-to-end: OrchestratorAgent with calculator tool."""



# ---------------------------------------------------------------------------
# Phase 4 integration tests
# ---------------------------------------------------------------------------


class TestHeuristicRewardWithTelemetry:
    """HeuristicRewardFunction scores using TelemetryRecord data."""

    def test_reward_from_telemetry_record(self):
        from grandpa.brain.learning._stubs import RoutingContext
        from grandpa.brain.learning.routing.heuristic_reward import (
            HeuristicRewardFunction,
        )

        rec = TelemetryRecord(
            timestamp=0.0,
            model_id="test-model",
            prompt_tokens=100,
            completion_tokens=50,
            total_tokens=150,
            latency_seconds=2.0,
            cost_usd=0.002,
        )
        rf = HeuristicRewardFunction()
        score = rf.compute(
            RoutingContext(query="test"),
            rec.model_id,
            "response",
            latency_seconds=rec.latency_seconds,
            cost_usd=rec.cost_usd,
            prompt_tokens=rec.prompt_tokens,
            completion_tokens=rec.completion_tokens,
        )
        assert 0.0 <= score <= 1.0


class TestRouterPolicyRegistryDiscovery:
    """RouterPolicyRegistry discovers both heuristic and learned."""

    def test_both_policies_registered(self):
        from grandpa.brain.learning import ensure_registered

        ensure_registered()
        assert RouterPolicyRegistry.contains("heuristic")
        assert RouterPolicyRegistry.contains("learned")

