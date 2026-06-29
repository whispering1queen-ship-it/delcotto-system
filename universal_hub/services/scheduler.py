"""Lightweight async scheduler for delayed and recurring jobs.

Used by plugins that need to run work after a delay or on an interval
without blocking the event loop.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Awaitable, Callable

logger = logging.getLogger("universal_hub.scheduler")

Job = Callable[[], Awaitable[None]]


class Scheduler:
    """Tracks background jobs so they can be cancelled on shutdown."""

    def __init__(self) -> None:
        self._jobs: dict[str, asyncio.Task] = {}

    def run_later(self, delay: float, job: Job) -> str:
        """Run ``job`` once after ``delay`` seconds. Returns a job id."""
        job_id = uuid.uuid4().hex

        async def _runner() -> None:
            try:
                await asyncio.sleep(delay)
                await job()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning("Scheduled job %s failed: %s", job_id, exc)
            finally:
                self._jobs.pop(job_id, None)

        self._jobs[job_id] = asyncio.create_task(_runner())
        return job_id

    def run_every(self, interval: float, job: Job) -> str:
        """Run ``job`` repeatedly every ``interval`` seconds. Returns a job id."""
        job_id = uuid.uuid4().hex

        async def _runner() -> None:
            try:
                while True:
                    await asyncio.sleep(interval)
                    await job()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning("Recurring job %s failed: %s", job_id, exc)
                self._jobs.pop(job_id, None)

        self._jobs[job_id] = asyncio.create_task(_runner())
        return job_id

    def cancel(self, job_id: str) -> bool:
        task = self._jobs.pop(job_id, None)
        if task and not task.done():
            task.cancel()
            return True
        return False

    async def shutdown(self) -> None:
        tasks = list(self._jobs.values())
        for task in tasks:
            task.cancel()
        for task in tasks:
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
        self._jobs.clear()
