"""Think tool — zero-cost reasoning scratchpad."""

from __future__ import annotations

from typing import Any

from grandpa.actions.tools._stubs import BaseTool, ToolSpec
from grandpa.platform.core.registry import ToolRegistry
from grandpa.platform.core.types import ToolResult


@ToolRegistry.register("think")
class ThinkTool(BaseTool):
    """Reasoning scratchpad that echoes input for chain-of-thought."""

    tool_id = "think"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="think",
            description=(
                "A reasoning scratchpad. Think through"
                " a problem step by step. Input is echoed."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "thought": {
                        "type": "string",
                        "description": "Your reasoning or thought process.",
                    },
                },
                "required": ["thought"],
            },
            category="reasoning",
            cost_estimate=0.0,
            latency_estimate=0.0,
        )

    def execute(self, **params: Any) -> ToolResult:
        thought = params.get("thought", "")
        return ToolResult(
            tool_name="think",
            content=thought,
            success=True,
        )


__all__ = ["ThinkTool"]
