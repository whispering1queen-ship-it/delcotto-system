"""Custom plugin: example template for extending the hub.

Copy this file and register new commands to add functionality without
touching the core. PING is provided as a simple connectivity check.
"""

from __future__ import annotations

from ..models.schemas import CommandResponse
from ..router import CommandContext, CommandRouter


async def handle_ping(ctx: CommandContext) -> CommandResponse:
    return CommandResponse(
        cmd="PONG",
        status="ok",
        data={"user": ctx.user.to_public(), "echo": ctx.command.data},
    )


def register(router: CommandRouter) -> None:
    router.register("PING", handle_ping)
