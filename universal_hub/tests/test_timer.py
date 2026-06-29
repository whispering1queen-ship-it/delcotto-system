"""Tests for the countdown timer, focusing on pause/resume correctness."""

import asyncio

import pytest

from universal_hub.services.timer import CountdownClock


async def test_counts_down_and_completes():
    ticks = []
    completed = asyncio.Event()

    async def on_tick(remaining):
        ticks.append(remaining)

    async def on_complete():
        completed.set()

    clock = CountdownClock(2, on_tick=on_tick, on_complete=on_complete)
    clock.start()
    await asyncio.wait_for(completed.wait(), timeout=5)

    assert ticks == [1, 0]
    assert clock.remaining == 0
    assert clock.status == "complete"


async def test_pause_resume_does_not_spawn_duplicate_tasks():
    ticks = []

    async def on_tick(remaining):
        ticks.append(remaining)

    clock = CountdownClock(5, on_tick=on_tick)
    clock.start()
    await asyncio.sleep(1.2)
    clock.pause()
    paused_remaining = clock.remaining
    assert clock.status == "paused"

    # Wait while paused: remaining must not change.
    await asyncio.sleep(1.2)
    assert clock.remaining == paused_remaining

    clock.resume()
    await asyncio.sleep(1.2)
    # Exactly one ticker should be running, so remaining decreased by ~1, not 2.
    assert clock.remaining == paused_remaining - 1
    clock.stop()


async def test_invalid_duration_rejected():
    with pytest.raises(ValueError):
        CountdownClock(0)
