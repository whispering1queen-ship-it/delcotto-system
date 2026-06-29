"""Application configuration loaded from environment variables.

All secrets and tunables are read from the environment so nothing
sensitive is ever hardcoded. A .env file is supported for local dev.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

try:
    # Optional: load .env if python-dotenv is installed.
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - dotenv is optional
    pass


def _get_bool(key: str, default: bool = False) -> bool:
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Immutable settings snapshot for the running process."""

    # --- Server ---
    host: str = field(default_factory=lambda: os.getenv("HUB_HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: int(os.getenv("HUB_PORT", "8765")))

    # --- Auth (JWT) ---
    jwt_secret: str = field(default_factory=lambda: os.getenv("JWT_SECRET", ""))
    jwt_algorithm: str = field(default_factory=lambda: os.getenv("JWT_ALGORITHM", "HS256"))
    # When disabled, connections are allowed without a token (useful for local dev).
    auth_enabled: bool = field(default_factory=lambda: _get_bool("AUTH_ENABLED", True))

    # --- Event signing (HMAC) ---
    # Falls back to the JWT secret if a dedicated signing secret is not set.
    signing_secret: str = field(
        default_factory=lambda: os.getenv("SIGNING_SECRET") or os.getenv("JWT_SECRET", "")
    )
    sign_events: bool = field(default_factory=lambda: _get_bool("SIGN_EVENTS", True))

    # --- AI (Gemini) ---
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    )

    @property
    def ai_enabled(self) -> bool:
        return bool(self.gemini_api_key)

    def validate(self) -> None:
        """Fail fast on obviously broken configuration."""
        if self.auth_enabled and not self.jwt_secret:
            raise RuntimeError(
                "AUTH_ENABLED is true but JWT_SECRET is not set. "
                "Set JWT_SECRET or set AUTH_ENABLED=false for local development."
            )
        if self.sign_events and not self.signing_secret:
            raise RuntimeError(
                "SIGN_EVENTS is true but no SIGNING_SECRET (or JWT_SECRET) is set."
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance for the process lifetime."""
    return Settings()
