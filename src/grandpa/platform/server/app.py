"""Grandpa's local API: health, paired devices, approvals and model text.

The PC runs it with ``grandpa serve``; the home-server node runs the same app
with ``headless=True`` (``grandpa server --headless``), where only the routes
in :mod:`grandpa.platform.server.headless` answer.
"""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI

logger = logging.getLogger(__name__)

VERSION = "1"


def _reminder_daemon() -> Any:
    """Reminders keep firing while the server runs; phones get a copy."""
    try:
        from grandpa.actions.scheduler_daemon import BackgroundSchedulerDaemon
        from grandpa.interface.devices.notifications import PhoneReminderNotifier

        return BackgroundSchedulerDaemon(reminder_notifier=PhoneReminderNotifier())
    except Exception as exc:  # noqa: BLE001 - the API still serves without it
        logger.debug("Reminder daemon not started: %s", exc)
        return None


def create_app(
    engine: Any,
    model: str,
    *,
    config: Any = None,
    speech_backend: Any = None,
    api_key: str = "",
    cors_origins: list[str] | None = None,
    headless: bool = False,
    start_reminders: bool = True,
) -> FastAPI:
    daemon = _reminder_daemon() if start_reminders else None

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if not headless:
            try:
                from grandpa.actions.pc_control import initialize_pc_control_store

                initialize_pc_control_store()
            except Exception as exc:  # noqa: BLE001
                logger.debug("PC control store not ready: %s", exc)
        if daemon is not None:
            daemon.start()
        try:
            yield
        finally:
            if daemon is not None:
                daemon.stop()

    app = FastAPI(title="Grandpa", version=VERSION, lifespan=lifespan)
    state = app.state
    state.engine = engine
    state.model = model
    state.config = config
    state.speech_backend = speech_backend
    state.headless = headless
    state.started_at = time.time()
    state.routine_scheduler_daemon = daemon

    @app.get("/health")
    async def health() -> dict[str, Any]:
        if state.headless:
            # The node is fine on its own; say whether the PC answers too.
            try:
                pc = bool(state.engine.health())
            except Exception:  # noqa: BLE001
                pc = False
            return {"status": "ok", "pc": pc}
        return {
            "status": "ok",
            "model": state.model,
            "uptime_seconds": round(time.time() - state.started_at),
        }

    from grandpa.platform.server.approval_routes import router as approvals
    from grandpa.platform.server.chat_routes import router as chat
    from grandpa.platform.server.device_routes import router as devices

    app.include_router(devices)
    app.include_router(approvals)
    app.include_router(chat)

    if cors_origins:
        from fastapi.middleware.cors import CORSMiddleware

        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        )

    from grandpa.platform.server.access import ApiAccess

    app.add_middleware(ApiAccess, api_key=api_key)

    if headless:
        from starlette.responses import JSONResponse

        from grandpa.brain.runtime.exceptions import RuntimeConnectionError
        from grandpa.platform.server.headless import (
            HeadlessRouteFilter,
            workflow_router,
        )

        @app.exception_handler(RuntimeConnectionError)
        async def _pc_asleep(_request, exc):
            return JSONResponse({"detail": str(exc)}, status_code=503)

        app.include_router(workflow_router)
        # Added last so it runs first: unserved routes answer 404 at once.
        app.add_middleware(HeadlessRouteFilter)

    return app


__all__ = ["create_app"]
