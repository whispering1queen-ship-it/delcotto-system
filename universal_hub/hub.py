"""The Universal Hub: central coordinator wiring services together.

The hub owns shared singletons (state, event bus, scheduler, AI service)
and the active countdown clock. Plugins receive the hub and use it to
drive timers and emit events.
"""

from __future__ import annotations

import logging
from typing import Optional

from .config import Settings, get_settings
from .events import EventBus
from .services.ai import AIService
from .services.scheduler import Scheduler
from .services.timer import CountdownClock
from .state import StateManager

logger = logging.getLogger("universal_hub.hub")


class UniversalHub:
    """Coordinates state, events, timers, scheduling, and AI."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.state = StateManager()
        self.events = EventBus(self.settings)
        self.scheduler = Scheduler()
        self.ai = AIService(self.settings)
        self.clock: Optional[CountdownClock] = None

    # --- Timer control -------------------------------------------------

    async def start_countdown(self, duration: int) -> None:
        """Start (or restart) the countdown and broadcast its lifecycle."""
        if self.clock:
            self.clock.stop()

        async def on_tick(remaining: int) -> None:
            await self.state.update("timer", status="running", remaining=remaining)
            await self.events.emit("TICK", remaining=remaining, duration=duration)

        async def on_complete() -> None:
            await self.state.update("timer", status="complete", remaining=0)
            await self.events.emit("COMPLETE", duration=duration)

        self.clock = CountdownClock(duration, on_tick=on_tick, on_complete=on_complete)
        self.clock.start()
        await self.state.update(
            "timer", status="running", remaining=duration, duration=duration
        )
        await self.events.emit("STARTED", remaining=duration, duration=duration)

    async def pause_countdown(self) -> bool:
        if not self.clock:
            return False
        self.clock.pause()
        await self.state.update("timer", status="paused", remaining=self.clock.remaining)
        await self.events.emit("PAUSED", remaining=self.clock.remaining)
        return True

    async def resume_countdown(self) -> bool:
        if not self.clock:
            return False
        self.clock.resume()
        await self.state.update("timer", status="running", remaining=self.clock.remaining)
        await self.events.emit("RESUMED", remaining=self.clock.remaining)
        return True

    async def stop_countdown(self) -> bool:
        if not self.clock:
            return False
        self.clock.stop()
        await self.state.update("timer", status="idle", remaining=0)
        await self.events.emit("STOPPED")
        return True

    # --- Lifecycle -----------------------------------------------------

    async def shutdown(self) -> None:
        if self.clock:
            self.clock.stop()
        await self.scheduler.shutdown()
        logger.info("Hub shut down")
