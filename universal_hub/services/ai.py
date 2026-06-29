"""AI roadmap planner backed by Google Gemini (google-genai).

The blocking ``generate_content`` call is offloaded to a worker thread via
``asyncio.to_thread`` so a slow AI request never freezes the event loop
(and therefore never stalls timer ticks for other clients).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from ..config import Settings, get_settings

logger = logging.getLogger("universal_hub.ai")


class AIService:
    """Thin wrapper around the Gemini client with lazy initialization."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self._settings = settings or get_settings()
        self._client = None
        self._init_error: Optional[str] = None

    @property
    def enabled(self) -> bool:
        return self._settings.ai_enabled

    def _get_client(self):
        if self._client is not None or self._init_error is not None:
            return self._client
        if not self._settings.gemini_api_key:
            self._init_error = "GEMINI_API_KEY is not configured"
            return None
        try:
            from google import genai

            self._client = genai.Client(api_key=self._settings.gemini_api_key)
        except Exception as exc:  # pragma: no cover - import/runtime guard
            self._init_error = f"Failed to initialize Gemini client: {exc}"
            logger.error(self._init_error)
        return self._client

    async def plan_learning_roadmap(self, duration: int, topic: str = "Python") -> str:
        """Generate a learning roadmap for ``topic`` given ``duration`` seconds."""
        client = self._get_client()
        if client is None:
            return self._init_error or "AI service unavailable"

        prompt = (
            f"I have {duration} seconds of focused time. "
            f"Create a concise, actionable learning roadmap for {topic}. "
            f"Break it into clearly timed steps that fit the available time."
        )

        try:
            response = await asyncio.to_thread(
                client.models.generate_content,
                model=self._settings.gemini_model,
                contents=prompt,
            )
            return getattr(response, "text", "") or "No content returned"
        except Exception as exc:
            logger.warning("AI request failed: %s", exc)
            return f"AI request failed: {exc}"
