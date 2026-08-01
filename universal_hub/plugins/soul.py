"""Soul plugin: the countdown "soul" mechanism and its controls.

Handles SOUL (start), PAUSE, RESUME, and STOP commands.
"""

from __future__ import annotations

from ..models.schemas import CommandResponse
from ..router import CommandContext, CommandRouter


async def handle_soul(ctx: CommandContext) -> CommandResponse:
    duration = ctx.command.duration
    if not duration or duration < 1:
        return CommandResponse(
            ok=False, cmd="SOUL", error="A positive 'duration' (seconds) is required"
        )
    await ctx.hub.start_countdown(duration)
    return CommandResponse(
        cmd="SOUL", status=f"Soul timer started for {duration} seconds"
    )


async def handle_pause(ctx: CommandContext) -> CommandResponse:
    ok = await ctx.hub.pause_countdown()
    if not ok:
        return CommandResponse(ok=False, cmd="PAUSE", error="No active timer")
    return CommandResponse(cmd="PAUSE", status="Paused")


async def handle_resume(ctx: CommandContext) -> CommandResponse:
    ok = await ctx.hub.resume_countdown()
    if not ok:
        return CommandResponse(ok=False, cmd="RESUME", error="No active timer")
    return CommandResponse(cmd="RESUME", status="Resumed")


async def handle_stop(ctx: CommandContext) -> CommandResponse:
    ok = await ctx.hub.stop_countdown()
    if not ok:
        return CommandResponse(ok=False, cmd="STOP", error="No active timer")
    return CommandResponse(cmd="STOP", status="Stopped")


def register(router: CommandRouter) -> None:
    router.register("SOUL", handle_soul)
    router.register("PAUSE", handle_pause)
    router.register("RESUME", handle_resume)
    router.register("STOP", handle_stop)
