"""Thread/async-safe state manager for the hub.

Holds shared, observable state (e.g. timer status) behind an async lock
so concurrent commands cannot corrupt it.
"""

from __future__ import annotations

import asyncio
from typing import Any, Optional


class StateManager:
    """A small async-safe key/value store with snapshotting."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {
            "timer": {"status": "idle", "remaining": 0, "duration": 0},
        }
        self._lock = asyncio.Lock()

    async def get(self, key: str, default: Any = None) -> Any:
        async with self._lock:
            return self._data.get(key, default)

    async def set(self, key: str, value: Any) -> None:
        async with self._lock:
            self._data[key] = value

    async def update(self, key: str, **fields: Any) -> dict[str, Any]:
        """Merge ``fields`` into a dict-valued entry and return the result."""
        async with self._lock:
            current = dict(self._data.get(key) or {})
            current.update(fields)
            self._data[key] = current
            return dict(current)

    async def snapshot(self) -> dict[str, Any]:
        """Return a deep-ish copy of the entire state for broadcasting."""
        async with self._lock:
            return {
                k: (dict(v) if isinstance(v, dict) else v)
                for k, v in self._data.items()
            }
