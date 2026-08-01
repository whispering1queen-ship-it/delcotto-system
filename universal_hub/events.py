"""Event bus with optional HMAC-signed payloads.

The bus lets services publish events (e.g. timer ticks) without knowing
who is listening. The WebSocket layer subscribes and fans events out to
connected clients. Every emitted envelope can be HMAC-signed so clients
can verify integrity.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import time
from typing import Any, Awaitable, Callable, Optional

from .config import Settings, get_settings

logger = logging.getLogger("universal_hub.events")

Subscriber = Callable[[dict[str, Any]], Awaitable[None]]


def sign_payload(payload: dict[str, Any], secret: str) -> dict[str, Any]:
    """Wrap ``payload`` with a deterministic HMAC-SHA256 signature."""
    msg = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return {"payload": payload, "sig": signature}


def verify_signature(envelope: dict[str, Any], secret: str) -> bool:
    """Constant-time verify a signed envelope produced by :func:`sign_payload`."""
    payload = envelope.get("payload")
    sig = envelope.get("sig")
    if payload is None or not isinstance(sig, str):
        return False
    expected = sign_payload(payload, secret)["sig"]
    return hmac.compare_digest(expected, sig)


class EventBus:
    """A minimal async pub/sub bus."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self._settings = settings or get_settings()
        self._subscribers: set[Subscriber] = set()
        self._lock = asyncio.Lock()

    async def subscribe(self, subscriber: Subscriber) -> None:
        async with self._lock:
            self._subscribers.add(subscriber)

    async def unsubscribe(self, subscriber: Subscriber) -> None:
        async with self._lock:
            self._subscribers.discard(subscriber)

    def envelope(self, event: str, **data: Any) -> dict[str, Any]:
        """Build an event envelope, signing it when enabled."""
        payload: dict[str, Any] = {"event": event, "ts": time.time(), **data}
        if self._settings.sign_events and self._settings.signing_secret:
            return sign_payload(payload, self._settings.signing_secret)
        return payload

    async def emit(self, event: str, **data: Any) -> None:
        """Publish an event to all current subscribers concurrently."""
        envelope = self.envelope(event, **data)
        async with self._lock:
            subscribers = list(self._subscribers)
        if not subscribers:
            return
        results = await asyncio.gather(
            *(self._safe_deliver(sub, envelope) for sub in subscribers),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, Exception):
                logger.warning("Subscriber delivery failed: %s", result)

    @staticmethod
    async def _safe_deliver(subscriber: Subscriber, envelope: dict[str, Any]) -> None:
        await subscriber(envelope)
