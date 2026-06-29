"""Tests for command routing and the REST API."""

import pytest
from fastapi.testclient import TestClient

from universal_hub.auth import User
from universal_hub.config import Settings
from universal_hub.hub import UniversalHub
from universal_hub.router import build_router


async def test_unknown_command_returns_error():
    hub = UniversalHub(Settings(auth_enabled=False, sign_events=False, signing_secret="x"))
    router = build_router()
    user = User(user_id="u1")
    resp = await router.dispatch(hub, {"cmd": "NOPE"}, user)
    assert resp.ok is False
    assert "Unknown command" in resp.error


async def test_soul_requires_duration():
    hub = UniversalHub(Settings(auth_enabled=False, sign_events=False, signing_secret="x"))
    router = build_router()
    user = User(user_id="u1")
    resp = await router.dispatch(hub, {"cmd": "SOUL"}, user)
    assert resp.ok is False


async def test_ping_roundtrip():
    hub = UniversalHub(Settings(auth_enabled=False, sign_events=False, signing_secret="x"))
    router = build_router()
    user = User(user_id="u1", role="user")
    resp = await router.dispatch(hub, {"cmd": "PING", "data": {"hello": "world"}}, user)
    assert resp.ok is True
    assert resp.cmd == "PONG"
    assert resp.data["echo"] == {"hello": "world"}


def test_health_endpoint(monkeypatch):
    # Disable auth/signing so the app boots without secrets.
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setenv("SIGN_EVENTS", "false")
    # Clear cached settings.
    from universal_hub import config

    config.get_settings.cache_clear()

    from universal_hub.app import app

    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

        status = client.get("/status")
        assert status.status_code == 200
        assert "timer" in status.json()
