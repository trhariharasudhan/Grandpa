"""Model text over HTTP: ``/v1/chat/completions`` and ``/v1/models``.

Plain model replies in the OpenAI response shape, so phones, the home-server
node and other local tools can use them. Nothing here runs an action, a tool
or anything on the desktop: commands go through ``/v1/devices/command``.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

router = APIRouter()

_ROLES = {"system", "user", "assistant"}


class ChatMessage(BaseModel):
    role: str
    content: str = ""


class ChatRequest(BaseModel):
    model: str = ""
    messages: list[ChatMessage] = Field(default_factory=list)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1, le=8192)


def _engine(request: Request) -> Any:
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        raise HTTPException(status_code=503, detail="No model is running.")
    return engine


@router.get("/v1/models")
async def models(request: Request) -> dict[str, Any]:
    engine = _engine(request)
    try:
        names = list(await run_in_threadpool(engine.list_models))
    except Exception:  # noqa: BLE001 - an asleep PC lists nothing
        names = []
    default = getattr(request.app.state, "model", "") or ""
    if default and default not in names:
        names.insert(0, default)
    return {"object": "list", "data": [{"id": n, "object": "model"} for n in names]}


@router.post("/v1/chat/completions")
async def chat(request: Request, body: ChatRequest) -> dict[str, Any]:
    from grandpa.platform.core.types import Message, Role

    engine = _engine(request)
    messages = [
        Message(role=Role(m.role), content=m.content)
        for m in body.messages
        if m.role in _ROLES
    ]
    if not messages:
        raise HTTPException(status_code=422, detail="No usable messages.")
    model = body.model or getattr(request.app.state, "model", "") or ""
    options: dict[str, Any] = {"model": model}
    if body.temperature is not None:
        options["temperature"] = body.temperature
    if body.max_tokens is not None:
        options["max_tokens"] = body.max_tokens
    result = await run_in_threadpool(lambda: engine.generate(messages, **options))
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": result.get("content", "")},
                "finish_reason": result.get("finish_reason", "stop") or "stop",
            }
        ],
        "usage": result.get("usage", {}) or {},
    }


__all__ = ["router"]
