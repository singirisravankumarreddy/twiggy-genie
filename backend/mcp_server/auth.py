"""Per-request Bearer token authentication for the Twiggy MCP server."""

from __future__ import annotations

from contextvars import ContextVar
from typing import Optional

from app.core.database import SessionLocal
from app.models.user import User
from app.services.auth_service import AuthError, authenticate_token

# Holds the authenticated bearer token for the active MCP HTTP request
_current_bearer_token: ContextVar[Optional[str]] = ContextVar("mcp_bearer_token", default=None)


def set_request_bearer_token(token: Optional[str]):
    """Bind the bearer token extracted from the HTTP Authorization header."""
    return _current_bearer_token.set(token)


def reset_request_bearer_token(reset_handle) -> None:
    _current_bearer_token.reset(reset_handle)


def get_request_bearer_token() -> Optional[str]:
    return _current_bearer_token.get()


def extract_bearer_from_headers(headers: dict[str, str] | list[tuple[bytes, bytes]]) -> Optional[str]:
    if isinstance(headers, dict):
        auth = headers.get("authorization") or headers.get("Authorization")
    else:
        auth = None
        for k, v in headers:
            if k.lower() == b"authorization":
                auth = v.decode("latin-1")
                break
    if not auth:
        return None
    parts = auth.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def resolve_authenticated_user(explicit_token: Optional[str] = None) -> tuple[User, object]:
    """Return (User, open SQLAlchemy Session) for the active MCP caller.

    Caller MUST close the returned session in a finally block.
    Raises AuthError if missing, invalid, revoked, or expired.
    """
    token = explicit_token or get_request_bearer_token()
    if not token:
        raise AuthError(
            "Authentication required. Pass Authorization: Bearer <token> header "
            "(obtain a token from POST /api/eval/token or POST /api/auth/login).",
            status_code=401,
        )
    db = SessionLocal()
    try:
        user, _tok = authenticate_token(db, token)
        return user, db
    except Exception:
        db.close()
        raise
