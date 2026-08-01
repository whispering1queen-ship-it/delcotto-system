"""WebSocket connection manager.

Tracks connected FastAPI WebSocket clients, subscribes once to the hub's
event bus, and fans every emitted event out to all clients. Outgoing
command replies and broadcast events share the same (optionally signed)
envelope format.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import WebSocket

from .hub import UniversalHub

logger = logging.getLogger("universal_hub.websocket")


class ConnectionManager:
    """Manages active WebSocket connections and event fan-out."""

    def __init__(self, hub: UniversalHub) -> None:
        self.hub = hub
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._subscribed = False

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def _on_event(self, envelope: dict[str, Any]) -> None:
        """Event-bus subscriber: broadcast an envelope to every client."""
        await self.broadcast(envelope)

    async def _ensure_subscribed(self) -> None:
        if not self._subscribed:
            await self.hub.events.subscribe(self._on_event)
            self._subscribed = True

    async def connect(self, ws: WebSocket) -> None:
        await self._ensure_subscribed()
        async with self._lock:
            self._clients.add(ws)
        logger.info("Client connected. Total: %d", self.client_count)
        # Send the current state to the freshly connected client.
        snapshot = await self.hub.state.snapshot()
        await self.send(ws, self.hub.events.envelope("STATE", **snapshot))

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)
        logger.info("Client disconnected. Total: %d", self.client_count)

    async def send(self, ws: WebSocket, envelope: dict[str, Any]) -> None:
        try:
            await ws.send_text(json.dumps(envelope))
        except Exception as exc:  # pragma: no cover - connection churn
            logger.debug("Send failed, dropping client: %s", exc)
            await self.disconnect(ws)

    async def broadcast(self, envelope: dict[str, Any]) -> None:
        async with self._lock:
            clients = list(self._clients)
        if not clients:
            return
        message = json.dumps(envelope)
        results = await asyncio.gather(
            *(self._safe_send(ws, message) for ws in clients),
            return_exceptions=True,
        )
        dead = [ws for ws, res in zip(clients, results) if isinstance(res, Exception)]
        if dead:
            async with self._lock:
                for ws in dead:
                    self._clients.discard(ws)

    @staticmethod
    async def _safe_send(ws: WebSocket, message: str) -> None:
        await ws.send_text(message)
