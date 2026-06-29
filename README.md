# delcotto-system

A small asyncio **WebSocket "Universal Hub"** with:

- a **countdown clock** that can be started, paused, resumed and stopped
- a **Gemini-powered** Python learning roadmap planner

## Setup

```bash
pip install -r requirements.txt
export GEMINI_API_KEY="your-key"   # required only for the PLAN command
python server.py
```

The server listens on `ws://localhost:8765` by default (override with `HOST` / `PORT`).

## Protocol

Clients send JSON commands; the server replies with JSON and broadcasts clock
events to all connected clients.

| Command  | Payload                         | Effect                                  |
| -------- | ------------------------------- | --------------------------------------- |
| `SOUL`   | `{"cmd":"SOUL","duration":60}`  | Start a countdown of `duration` seconds |
| `PAUSE`  | `{"cmd":"PAUSE"}`               | Pause the countdown                     |
| `RESUME` | `{"cmd":"RESUME"}`              | Resume from the remaining time          |
| `STOP`   | `{"cmd":"STOP"}`                | Stop and reset the countdown            |
| `STATE`  | `{"cmd":"STATE"}`               | Get the current clock snapshot          |
| `PLAN`   | `{"cmd":"PLAN","duration":600}` | Get an AI Python roadmap (sent to you)  |

Server-pushed messages: `TICK` (each second), `COMPLETE` (countdown ended),
`STATE` (snapshot), `PLAN_RESULT`, plus `status` / `error` strings.
