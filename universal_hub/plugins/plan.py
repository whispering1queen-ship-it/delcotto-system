"""Plan plugin: AI-generated learning roadmap.

Handles the PLAN command by delegating to the hub's AI service.
"""

from __future__ import annotations

from ..models.schemas import CommandResponse
from ..router import CommandContext, CommandRouter


async def handle_plan(ctx: CommandContext) -> CommandResponse:
    duration = ctx.command.duration or 60
    topic = ctx.command.topic or "Python"
    plan_text = await ctx.hub.ai.plan_learning_roadmap(duration, topic=topic)
    return CommandResponse(
        cmd="PLAN_RESULT",
        status="ok",
        data={"plan": plan_text, "topic": topic, "duration": duration},
    )


def register(router: CommandRouter) -> None:
    router.register("PLAN", handle_plan)
