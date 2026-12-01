"""Tests for BoundaryGuard — scanning at device exit points."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

from grandpa.platform.core.types import ToolCall

# ---------------------------------------------------------------------------
# Lightweight mock scanners that don't depend on Rust
# ---------------------------------------------------------------------------


@dataclass
class _Finding:
    pattern_name: str
    matched_text: str
    threat_level: str = "CRITICAL"


@dataclass
class _ScanResult:
    findings: List[_Finding] = field(default_factory=list)


class _MockSecretScanner:
    """Regex-only secret scanner for testing without Rust."""

    _PATTERNS = [
        ("openai_key", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
        ("aws_key", re.compile(r"AKIA[0-9A-Z]{16}")),
        ("slack_token", re.compile(r"xoxb-[0-9A-Za-z\-]+")),
    ]

    def scan(self, text: str) -> _ScanResult:
        findings = []
        for name, pattern in self._PATTERNS:
            for m in pattern.finditer(text):
                findings.append(_Finding(pattern_name=name, matched_text=m.group()))
        return _ScanResult(findings=findings)

    def redact(self, text: str) -> str:
        for name, pattern in self._PATTERNS:
            text = pattern.sub(f"[REDACTED:{name}]", text)
        return text




# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestBoundaryGuardScanOutbound:
    """scan_outbound should detect and redact secrets/PII."""







class TestBoundaryGuardCheckOutbound:
    """check_outbound should redact secrets in tool call arguments."""





class TestBoundaryGuardDisabled:
    """When disabled, BoundaryGuard should pass everything through."""



class TestEngineTagging:
    """Cloud engines must have is_cloud=True, local engines is_cloud=False."""

    def test_inference_engine_default_is_local(self) -> None:
        from grandpa.brain.engine._stubs import InferenceEngine

        assert InferenceEngine.is_cloud is False

    def test_ollama_engine_is_local(self) -> None:
        from grandpa.brain.engine.ollama import OllamaEngine

        assert OllamaEngine.is_cloud is False


class TestToolTagging:
    """External tools must have is_local=False, local tools is_local=True."""

    def test_base_tool_default_is_local(self) -> None:
        from grandpa.actions.tools._stubs import BaseTool

        assert BaseTool.is_local is True

    def test_web_search_is_external(self) -> None:
        from grandpa.actions.tools.web_search import WebSearchTool

        assert WebSearchTool.is_local is False


    def test_think_tool_is_local(self) -> None:
        from grandpa.actions.tools.think import ThinkTool

        assert ThinkTool.is_local is True

    def test_calculator_is_local(self) -> None:
        from grandpa.actions.tools.calculator import CalculatorTool

        assert CalculatorTool.is_local is True


class TestToolExecutorBoundaryIntegration:
    """ToolExecutor should use BoundaryGuard for external tool calls."""

    def _make_executor(self, boundary_guard=None):
        from grandpa.actions.tools._stubs import BaseTool, ToolExecutor, ToolSpec

        class FakeExternalTool(BaseTool):
            tool_id = "fake_external"
            is_local = False

            @property
            def spec(self):
                return ToolSpec(
                    name="fake_external",
                    description="test",
                    parameters={
                        "type": "object",
                        "properties": {"q": {"type": "string"}},
                    },
                )

            def execute(self, **params):
                from grandpa.platform.core.types import ToolResult

                return ToolResult(
                    tool_name="fake_external",
                    content=f"result for {params.get('q', '')}",
                    success=True,
                )

        return ToolExecutor(
            tools=[FakeExternalTool()],
            boundary_guard=boundary_guard,
        )


    def test_no_guard_passes_through(self) -> None:
        executor = self._make_executor(boundary_guard=None)
        tc = ToolCall(
            id="t2",
            name="fake_external",
            arguments='{"q": "sk-proj-abc123def456ghi789jkl012mno345pqr678stu"}',
        )
        result = executor.execute(tc)
        assert "sk-proj-" in result.content
