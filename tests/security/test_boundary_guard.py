"""Tests for BoundaryGuard — scanning at device exit points."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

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
        from grandpa.ai.engine.contract import InferenceEngine

        assert InferenceEngine.is_cloud is False

    def test_ollama_engine_is_local(self) -> None:
        from grandpa.ai.engine.ollama import OllamaEngine

        assert OllamaEngine.is_cloud is False




