"""Tests for the event bus and HMAC signing."""

import asyncio

from universal_hub.config import Settings
from universal_hub.events import EventBus, sign_payload, verify_signature


def test_sign_and_verify_roundtrip():
    payload = {"event": "TICK", "remaining": 5}
    envelope = sign_payload(payload, "secret")
    assert verify_signature(envelope, "secret")
    assert not verify_signature(envelope, "wrong-secret")


def test_tampered_payload_fails_verification():
    envelope = sign_payload({"event": "TICK", "remaining": 5}, "secret")
    envelope["payload"]["remaining"] = 999
    assert not verify_signature(envelope, "secret")


async def test_event_bus_delivers_to_subscribers():
    settings = Settings(sign_events=False, signing_secret="x")
    bus = EventBus(settings)
    received = []

    async def sub(env):
        received.append(env)

    await bus.subscribe(sub)
    await bus.emit("TICK", remaining=3)
    assert len(received) == 1
    assert received[0]["event"] == "TICK"
    assert received[0]["remaining"] == 3

    await bus.unsubscribe(sub)
    await bus.emit("TICK", remaining=2)
    assert len(received) == 1
