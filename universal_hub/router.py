"""Command router: maps command names to plugin handlers.

Handlers are async callables that receive a :class:`CommandContext` and
return a :class:`CommandResponse`. The router validates the raw command,
enforces optional role requirements, and dispatches.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional

from .auth import User
from .hub import UniversalHub
from .models.schemas import Command, CommandResponse

logger = logging.getLogger("universal_hub.router")


@dataclass
class CommandContext:
    hub: UniversalHub
    command: Command
    user: User


Handler = Callable[[CommandContext], Awaitable[CommandResponse]]


@dataclass
class _Registration:
    handler: Handler
    required_role: Optional[str] = None


class CommandRouter:
    """Registry and dispatcher for hub commands."""

    def __init__(self) -> None:
        self._handlers: dict[str, _Registration] = {}

    def register(
        self,
        cmd: str,
        handler: Handler,
        required_role: Optional[str] = None,
    ) -> None:
        key = cmd.upper()
        if key in self._handlers:
            logger.warning("Overriding existing handler for command %s", key)
        self._handlers[key] = _Registration(handler, required_role)

    def commands(self) -> list[str]:
        return sorted(self._handlers)

    async def dispatch(
        self, hub: UniversalHub, raw: dict, user: User
    ) -> CommandResponse:
        """Validate ``raw`` into a Command and route to the handler."""
        try:
            command = Command.model_validate(raw)
        except Exception as exc:
            return CommandResponse(ok=False, cmd=str(raw.get("cmd", "")), error=f"Invalid command: {exc}")

        key = command.cmd.upper()
        registration = self._handlers.get(key)
        if registration is None:
            return CommandResponse(ok=False, cmd=key, error=f"Unknown command: {key}")

        if registration.required_role and user.role != registration.required_role:
            return CommandResponse(
                ok=False, cmd=key, error="Insufficient permissions"
            )

        ctx = CommandContext(hub=hub, command=command, user=user)
        try:
            return await registration.handler(ctx)
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Handler for %s raised", key)
            return CommandResponse(ok=False, cmd=key, error=f"Handler error: {exc}")


def build_router() -> CommandRouter:
    """Create a router with all bundled plugins registered."""
    from .plugins import PLUGINS

    router = CommandRouter()
    for plugin in PLUGINS:
        plugin.register(router)
    return router
