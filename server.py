"""
Universal Hub - WebSocket server.

A small asyncio WebSocket server that exposes a shared "hub" with:
  - a countdown clock that can be started, paused, resumed and stopped
  - a Gemini-powered Python learning roadmap planner

Run with:
    export GEMINI_API_KEY="your-key"
    python server.py
"""

import asyncio
import json
import logging
import os
import signal
from typing import Optional, Set

import websockets
from websockets.legacy.server import WebSocketServerProtocol

try:
    # The official google-genai SDK (https://pypi.org/project/google-genai/)
    from google import genai
except ImportError:  # pragma: no cover - the dependency is optional at runtime
    genai = None


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("hub")


class CountdownClock:
    """A countdown clock that supports pausing, resuming and stopping.

    All callbacks are async and are awaited on the event loop, so the clock
    can safely push updates to connected WebSocket clients.
    """

    def __init__(self, duration: int, on_tick=None, on_complete=None):
        if duration <= 0:
            raise ValueError("duration must be a positive number of seconds")
        self.duration = duration
        self.remaining = duration
        self.on_tick = on_tick
        self.on_complete = on_complete
        self.is_running = False
        self._task: Optional[asyncio.Task] = None

    def start(self) -> None:
        """Start (or restart) the countdown from the current remaining time."""
        self._cancel_task()
        self.is_running = True
        self._task = asyncio.create_task(self._run())

    async def _run(self) -> None:
        try:
            while self.remaining > 0 and self.is_running:
                await asyncio.sleep(1)
                # Re-check after the sleep so a pause during the second is honored.
                if not self.is_running:
                    return
                self.remaining -= 1
                if self.on_tick:
                    await self.on_tick(self.remaining)

            if self.remaining <= 0 and self.is_running:
                self.is_running = False
                if self.on_complete:
                    await self.on_complete()
        except asyncio.CancelledError:
            # Normal on stop()/restart - swallow so it doesn't surface as an error.
            pass

    def pause(self) -> None:
        if not self.is_running:
            return
        log.info("Clock paused at %ss remaining", self.remaining)
        self.is_running = False
        self._cancel_task()

    def resume(self) -> None:
        if self.is_running or self.remaining <= 0:
            return
        log.info("Clock resumed with %ss remaining", self.remaining)
        self.start()

    def stop(self) -> None:
        log.info("Clock stopped")
        self.is_running = False
        self._cancel_task()
        self.remaining = 0

    def _cancel_task(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
        self._task = None

    def snapshot(self) -> dict:
        return {
            "duration": self.duration,
            "remaining": self.remaining,
            "is_running": self.is_running,
        }


class UniversalHub:
    """Holds the shared clock and the Gemini client."""

    def __init__(self, gemini_api_key: Optional[str] = None):
        self.clock: Optional[CountdownClock] = None
        self.broadcast = None  # set by the server; async fn(dict) -> None

        self.gemini_client = None
        if gemini_api_key and genai is not None:
            self.gemini_client = genai.Client(api_key=gemini_api_key)
        elif gemini_api_key and genai is None:
            log.warning("google-genai is not installed; PLAN command will be unavailable")

    def soul(self, duration: int) -> None:
        """Start the countdown (the hub's 'soul' mechanism)."""
        log.info("Starting countdown of %ss", duration)
        if self.clock:
            self.clock.stop()

        self.clock = CountdownClock(
            duration=duration,
            on_tick=self._on_tick,
            on_complete=self._on_complete,
        )
        self.clock.start()

    async def _on_tick(self, remaining: int) -> None:
        if self.broadcast:
            await self.broadcast({"cmd": "TICK", "remaining": remaining})

    async def _on_complete(self) -> None:
        log.info("Countdown finished")
        if self.broadcast:
            await self.broadcast({"cmd": "COMPLETE"})

    async def plan_learning_roadmap(self, duration: int) -> str:
        """Ask Gemini to build a Python learning roadmap for the given budget."""
        if not self.gemini_client:
            return "Gemini API key not configured"

        prompt = (
            f"I have {duration} seconds. Create a concise, well-structured "
            f"learning roadmap for Python that fits that time budget."
        )

        try:
            # generate_content is blocking, so run it off the event loop.
            response = await asyncio.to_thread(
                self.gemini_client.models.generate_content,
                model="gemini-2.5-flash",
                contents=prompt,
            )
            return response.text
        except Exception as e:  # noqa: BLE001 - surface any SDK/network error to client
            log.exception("AI request failed")
            return f"AI request failed: {e}"


# --- Server wiring -----------------------------------------------------------

clients: Set[WebSocketServerProtocol] = set()
hub = UniversalHub(gemini_api_key=os.environ.get("GEMINI_API_KEY"))


async def broadcast(payload: dict) -> None:
    """Send a JSON payload to every connected client."""
    if not clients:
        return
    message = json.dumps(payload)
    results = await asyncio.gather(
        *(ws.send(message) for ws in clients),
        return_exceptions=True,
    )
    for result in results:
        if isinstance(result, Exception):
            log.debug("Failed to deliver to a client: %s", result)


hub.broadcast = broadcast


async def handler(ws: WebSocketServerProtocol) -> None:
    """Handle a single WebSocket connection."""
    clients.add(ws)
    log.info("Client connected. Total clients: %d", len(clients))
    try:
        # Send the current clock state to the newly connected client.
        if hub.clock:
            await ws.send(json.dumps({"cmd": "STATE", **hub.clock.snapshot()}))

        async for message in ws:
            try:
                data = json.loads(message)
            except json.JSONDecodeError:
                await ws.send(json.dumps({"error": "Invalid JSON format"}))
                continue

            cmd = str(data.get("cmd", "")).upper()
            log.info("Received command: %s", cmd or "<empty>")

            if cmd == "SOUL":
                try:
                    duration = int(data.get("duration", 0))
                except (TypeError, ValueError):
                    await ws.send(json.dumps({"error": "duration must be an integer"}))
                    continue
                if duration <= 0:
                    await ws.send(json.dumps({"error": "duration must be > 0"}))
                    continue
                hub.soul(duration)
                await broadcast({"status": f"Soul timer started for {duration} seconds"})

            elif cmd == "PLAN":
                try:
                    duration = int(data.get("duration", 0))
                except (TypeError, ValueError):
                    await ws.send(json.dumps({"error": "duration must be an integer"}))
                    continue
                plan_text = await hub.plan_learning_roadmap(duration)
                await ws.send(json.dumps({"cmd": "PLAN_RESULT", "plan": plan_text}))

            elif cmd == "PAUSE":
                if hub.clock:
                    hub.clock.pause()
                    await broadcast({"status": "Paused", "remaining": hub.clock.remaining})
                else:
                    await ws.send(json.dumps({"error": "No active clock"}))

            elif cmd == "RESUME":
                if hub.clock:
                    hub.clock.resume()
                    await broadcast({"status": "Resumed", "remaining": hub.clock.remaining})
                else:
                    await ws.send(json.dumps({"error": "No active clock"}))

            elif cmd == "STOP":
                if hub.clock:
                    hub.clock.stop()
                    await broadcast({"status": "Stopped"})
                else:
                    await ws.send(json.dumps({"error": "No active clock"}))

            elif cmd == "STATE":
                snapshot = hub.clock.snapshot() if hub.clock else {"remaining": 0, "is_running": False}
                await ws.send(json.dumps({"cmd": "STATE", **snapshot}))

            else:
                await ws.send(json.dumps({"error": f"Unknown command: {cmd}"}))

    except websockets.exceptions.ConnectionClosed:
        pass
    except Exception:  # noqa: BLE001
        log.exception("Error handling message")
    finally:
        clients.discard(ws)
        log.info("Client disconnected. Total clients: %d", len(clients))


async def main() -> None:
    host = os.environ.get("HOST", "localhost")
    port = int(os.environ.get("PORT", "8765"))

    if not os.environ.get("GEMINI_API_KEY"):
        log.warning("GEMINI_API_KEY is not set; the PLAN command will be unavailable")

    stop = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # pragma: no cover - e.g. on Windows
            pass

    log.info("Starting WebSocket server on ws://%s:%d", host, port)
    async with websockets.serve(handler, host, port):
        await stop.wait()
    log.info("Server shut down gracefully.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nServer shut down gracefully.")
