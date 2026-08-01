"""FastAPI application exposing the Universal Hub over REST and WebSocket.

REST endpoints:
    GET  /health                 - liveness probe
    GET  /status                 - timer + client + AI status
    POST /soul                   - start the countdown
    POST /soul/pause             - pause
    POST /soul/resume            - resume
    POST /soul/stop              - stop
    POST /plan                   - AI learning roadmap

WebSocket:
    /ws?token=<jwt>              - bidirectional command channel
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect

from .auth import AuthError, User, extract_token_from_query, verify_token
from .config import get_settings
from .hub import UniversalHub
from .models.schemas import (
    CommandResponse,
    PlanRequest,
    PlanResponse,
    SoulRequest,
    StatusResponse,
)
from .router import build_router
from .websocket import ConnectionManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("universal_hub.app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.validate()
    app.state.hub = UniversalHub(settings)
    app.state.router = build_router()
    app.state.manager = ConnectionManager(app.state.hub)
    logger.info(
        "Universal Hub started (auth=%s, sign_events=%s, ai=%s)",
        settings.auth_enabled,
        settings.sign_events,
        settings.ai_enabled,
    )
    try:
        yield
    finally:
        await app.state.hub.shutdown()


app = FastAPI(title="Universal Hub", version="1.0.0", lifespan=lifespan)


# --- Dependencies ------------------------------------------------------


def get_hub() -> UniversalHub:
    return app.state.hub


async def require_user(authorization: Optional[str] = Header(default=None)) -> User:
    """REST auth dependency: verifies an ``Authorization: Bearer`` token."""
    settings = get_settings()
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    try:
        return verify_token(token, settings)
    except AuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


# --- REST endpoints ----------------------------------------------------


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/status", response_model=StatusResponse)
async def status(hub: UniversalHub = Depends(get_hub)) -> StatusResponse:
    snapshot = await hub.state.snapshot()
    return StatusResponse(
        timer=snapshot.get("timer", {}),
        clients=app.state.manager.client_count,
        ai_enabled=hub.settings.ai_enabled,
    )


@app.post("/soul", response_model=CommandResponse)
async def soul(
    req: SoulRequest,
    hub: UniversalHub = Depends(get_hub),
    user: User = Depends(require_user),
) -> CommandResponse:
    await hub.start_countdown(req.duration)
    return CommandResponse(cmd="SOUL", status=f"Soul timer started for {req.duration} seconds")


@app.post("/soul/pause", response_model=CommandResponse)
async def soul_pause(
    hub: UniversalHub = Depends(get_hub), user: User = Depends(require_user)
) -> CommandResponse:
    ok = await hub.pause_countdown()
    return CommandResponse(ok=ok, cmd="PAUSE", status="Paused" if ok else None,
                           error=None if ok else "No active timer")


@app.post("/soul/resume", response_model=CommandResponse)
async def soul_resume(
    hub: UniversalHub = Depends(get_hub), user: User = Depends(require_user)
) -> CommandResponse:
    ok = await hub.resume_countdown()
    return CommandResponse(ok=ok, cmd="RESUME", status="Resumed" if ok else None,
                           error=None if ok else "No active timer")


@app.post("/soul/stop", response_model=CommandResponse)
async def soul_stop(
    hub: UniversalHub = Depends(get_hub), user: User = Depends(require_user)
) -> CommandResponse:
    ok = await hub.stop_countdown()
    return CommandResponse(ok=ok, cmd="STOP", status="Stopped" if ok else None,
                           error=None if ok else "No active timer")


@app.post("/plan", response_model=PlanResponse)
async def plan(
    req: PlanRequest,
    hub: UniversalHub = Depends(get_hub),
    user: User = Depends(require_user),
) -> PlanResponse:
    plan_text = await hub.ai.plan_learning_roadmap(req.duration, topic=req.topic)
    return PlanResponse(plan=plan_text, topic=req.topic, duration=req.duration)


# --- WebSocket endpoint ------------------------------------------------


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    settings = get_settings()
    token = extract_token_from_query(ws.scope.get("query_string", b"").decode())

    try:
        user = verify_token(token, settings)
    except AuthError as exc:
        await ws.accept()
        await ws.close(code=exc.code, reason=str(exc))
        return

    await ws.accept()
    manager: ConnectionManager = app.state.manager
    hub: UniversalHub = app.state.hub
    router = app.state.router

    await manager.connect(ws)
    try:
        while True:
            try:
                raw = await ws.receive_json()
            except WebSocketDisconnect:
                break
            except Exception:
                await manager.send(ws, hub.events.envelope("ERROR", error="Invalid JSON"))
                continue

            response = await router.dispatch(hub, raw, user)
            await manager.send(ws, hub.events.envelope("RESPONSE", **response.model_dump()))
    finally:
        await manager.disconnect(ws)


def run() -> None:
    """Entry point for ``python -m universal_hub`` / console script."""
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "universal_hub.app:app",
        host=settings.host,
        port=settings.port,
        log_level="info",
    )
