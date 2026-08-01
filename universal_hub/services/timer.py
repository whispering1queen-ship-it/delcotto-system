"""Countdown timer service.

A single async task drives the countdown. Pause/resume/stop manipulate a
single task so overlapping loops can never be spawned (the original bug
where resume created a second concurrent ticker).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, Optional

logger = logging.getLogger("universal_hub.timer")

TickCallback = Callable[[int], Awaitable[None]]
CompleteCallback = Callable[[], Awaitable[None]]


class CountdownClock:
    """An async countdown that supports pause, resume, and stop."""

    def __init__(
        self,
        duration: int,
        on_tick: Optional[TickCallback] = None,
        on_complete: Optional[CompleteCallback] = None,
    ) -> None:
        if duration <= 0:
            raise ValueError("duration must be a positive integer")
        self.duration = duration
        self.remaining = duration
        self.on_tick = on_tick
        self.on_complete = on_complete
        self.is_running = False
        self._task: Optional[asyncio.Task] = None

    @property
    def status(self) -> str:
        if self.remaining <= 0:
            return "complete"
        if self.is_running:
            return "running"
        if self._task is not None:
            return "paused"
        return "idle"

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self.is_running = True
        self._task = asyncio.create_task(self._run())

    async def _run(self) -> None:
        try:
            while self.remaining > 0 and self.is_running:
                await asyncio.sleep(1)
                if not self.is_running:
                    break
                self.remaining -= 1
                if self.on_tick:
                    await self.on_tick(self.remaining)
            if self.remaining <= 0 and self.on_complete:
                await self.on_complete()
        except asyncio.CancelledError:
            logger.debug("Countdown task cancelled")
            raise

    def pause(self) -> None:
        """Pause by stopping the ticking task; ``remaining`` is preserved."""
        if not self.is_running:
            return
        self.is_running = False
        if self._task and not self._task.done():
            self._task.cancel()

    def resume(self) -> None:
        """Resume from the preserved ``remaining`` value."""
        if self.is_running or self.remaining <= 0:
            return
        self.is_running = True
        self._task = asyncio.create_task(self._run())

    def stop(self) -> None:
        self.is_running = False
        if self._task and not self._task.done():
            self._task.cancel()
        self._task = None
        self.remaining = 0
