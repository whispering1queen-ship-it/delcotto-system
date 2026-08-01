"""Pydantic models shared by the REST endpoints and WebSocket router."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class Command(BaseModel):
    """A generic command envelope received over the WebSocket."""

    cmd: str = Field(..., description="Command name, e.g. SOUL, PLAN, PAUSE.")
    duration: Optional[int] = Field(
        default=None, ge=1, description="Duration in seconds for timed commands."
    )
    topic: Optional[str] = Field(
        default=None, description="Topic for the AI roadmap planner."
    )
    data: dict[str, Any] = Field(default_factory=dict)


class CommandResponse(BaseModel):
    ok: bool = True
    cmd: str
    status: Optional[str] = None
    error: Optional[str] = None
    data: dict[str, Any] = Field(default_factory=dict)


class SoulRequest(BaseModel):
    duration: int = Field(..., ge=1, description="Countdown duration in seconds.")


class PlanRequest(BaseModel):
    duration: int = Field(..., ge=1)
    topic: str = Field(default="Python")


class PlanResponse(BaseModel):
    plan: str
    topic: str
    duration: int


class StatusResponse(BaseModel):
    timer: dict[str, Any]
    clients: int
    ai_enabled: bool
