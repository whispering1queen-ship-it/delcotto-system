"""JWT authentication helpers.

Verifies bearer tokens passed either as a query-string ``token`` param
(WebSocket) or an ``Authorization: Bearer ...`` header (REST).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

import jwt

from .config import Settings, get_settings

logger = logging.getLogger("universal_hub.auth")


@dataclass(frozen=True)
class User:
    """Authenticated principal derived from a verified JWT."""

    user_id: str
    role: str = "user"
    claims: dict[str, Any] | None = None

    @classmethod
    def from_claims(cls, claims: dict[str, Any]) -> "User":
        return cls(
            user_id=str(claims.get("user_id") or claims.get("sub") or "anonymous"),
            role=str(claims.get("role", "user")),
            claims=claims,
        )

    def to_public(self) -> dict[str, str]:
        return {"user_id": self.user_id, "role": self.role}


class AuthError(Exception):
    """Raised when authentication fails."""

    def __init__(self, message: str, code: int = 4403) -> None:
        super().__init__(message)
        self.code = code


def verify_token(token: str, settings: Optional[Settings] = None) -> User:
    """Decode and verify a JWT, returning the authenticated ``User``.

    Raises :class:`AuthError` on any failure.
    """
    settings = settings or get_settings()

    if not settings.auth_enabled:
        # Auth disabled: treat everyone as an anonymous user.
        return User(user_id="anonymous", role="dev")

    if not token:
        raise AuthError("Missing token", code=4401)

    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("Token expired", code=4403) from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError("Invalid token", code=4403) from exc

    return User.from_claims(claims)


def extract_token_from_query(query_string: str) -> str:
    """Pull ``token=...`` out of a raw query string."""
    if not query_string:
        return ""
    for part in query_string.split("&"):
        if part.startswith("token="):
            return part.split("=", 1)[1].strip()
    return ""
