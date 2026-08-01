# delcotto-system — Universal Hub

A modular **FastAPI + WebSocket "Universal Hub"** featuring:

- a **countdown clock** that can be started, paused, resumed, and stopped
- a **Gemini-powered** learning roadmap planner
- **JWT authentication** and optional **HMAC-signed events**
- a plugin-based **command router**, an **event bus**, a **state manager**, and a **scheduler**

## Architecture

```
universal_hub/
├── app.py            FastAPI app (REST + WebSocket)
├── config.py         Env-driven settings
├── auth.py           JWT verification
├── events.py         Event bus + HMAC signing
├── state.py          Async-safe state manager
├── hub.py            Central coordinator
├── router.py         Command router
├── websocket.py      Connection manager / fan-out
├── services/
│   ├── ai.py         Gemini roadmap planner (non-blocking)
│   ├── timer.py      Countdown clock
│   └── scheduler.py  Delayed / recurring jobs
├── plugins/          soul, plan, custom commands
├── models/           Pydantic schemas
└── tests/            pytest suite
```

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env        # then fill in JWT_SECRET and GEMINI_API_KEY
python -m universal_hub     # or: uvicorn universal_hub.app:app --port 8765
```

For local development without tokens, set `AUTH_ENABLED=false` and `SIGN_EVENTS=false`.

## REST API

| Method | Path           | Body                                   | Effect                       |
| ------ | -------------- | -------------------------------------- | ---------------------------- |
| GET    | `/health`      | —                                      | Liveness probe               |
| GET    | `/status`      | —                                      | Timer + client + AI status   |
| POST   | `/soul`        | `{"duration": 60}`                     | Start a countdown            |
| POST   | `/soul/pause`  | —                                      | Pause the countdown          |
| POST   | `/soul/resume` | —                                      | Resume from remaining time   |
| POST   | `/soul/stop`   | —                                      | Stop and reset               |
| POST   | `/plan`        | `{"duration": 600, "topic": "Python"}` | AI learning roadmap          |

REST endpoints require an `Authorization: Bearer <jwt>` header when auth is enabled.

## WebSocket Protocol

Connect to `ws://<host>:8765/ws?token=<jwt>`. Send JSON commands; the server
replies and broadcasts clock events to all connected clients.

| Command  | Payload                                       | Effect                            |
| -------- | --------------------------------------------- | --------------------------------- |
| `SOUL`   | `{"cmd":"SOUL","duration":60}`                | Start a countdown                 |
| `PAUSE`  | `{"cmd":"PAUSE"}`                             | Pause the countdown               |
| `RESUME` | `{"cmd":"RESUME"}`                            | Resume from remaining time        |
| `STOP`   | `{"cmd":"STOP"}`                              | Stop and reset                    |
| `PLAN`   | `{"cmd":"PLAN","duration":600,"topic":"Go"}`  | Get an AI roadmap                 |
| `PING`   | `{"cmd":"PING","data":{...}}`                 | Connectivity check (returns PONG) |

Server-pushed events: `STATE` (on connect), `STARTED`, `TICK` (each second),
`PAUSED`, `RESUMED`, `STOPPED`, `COMPLETE`, plus `RESPONSE` (command replies)
and `ERROR`. When `SIGN_EVENTS=true`, every message is wrapped as
`{"payload": {...}, "sig": "<hmac-sha256>"}`.

## Docker

```bash
docker build -t universal-hub .
docker run -p 8765:8765 --env-file .env universal-hub
```

## Tests

```bash
pytest
```
