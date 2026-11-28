"""DSA Runway Authentication Module.

Provides lightweight user context and guest access.
"""

from typing import Optional
from fastapi import Header
from pydantic import BaseModel

AUTH_ENABLED = False


class AuthUser(BaseModel):
    user_id: str
    email: Optional[str] = "demo@example.com"
    raw: dict = {}


def get_current_user(authorization: str = Header(None)) -> AuthUser:
    """FastAPI dependency for current user."""
    return AuthUser(user_id="guest-user", email="guest@example.com")


def get_optional_user(authorization: str = Header(None)) -> Optional[AuthUser]:
    """FastAPI dependency for optional guest user."""
    return AuthUser(user_id="guest-user", email="guest@example.com")


def verify_token(token: Optional[str]) -> Optional[AuthUser]:
    """Verify raw token for WebSocket or query param."""
    if token:
        return AuthUser(user_id="guest-user", email="guest@example.com")
    return None
