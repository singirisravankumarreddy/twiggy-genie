"""FastAPI dependencies for DB sessions and Bearer token authentication."""

from __future__ import annotations

from typing import Optional

from fastapi import Depends, HTTPException, Header, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import AuthToken, User
from app.services.auth_service import AuthError, authenticate_token


def extract_bearer_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def get_current_auth(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> tuple[User, AuthToken]:
    raw_token = extract_bearer_token(authorization)
    try:
        return authenticate_token(db, raw_token)
    except AuthError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user(auth: tuple[User, AuthToken] = Depends(get_current_auth)) -> User:
    return auth[0]


def get_optional_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[User]:
    raw_token = extract_bearer_token(authorization)
    if not raw_token:
        return None
    try:
        user, _ = authenticate_token(db, raw_token)
        return user
    except AuthError:
        return None


def get_user_for_sse(
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate SSE EventSource streams (supports Authorization header or ?token=)."""
    raw_token = extract_bearer_token(authorization) or (token.strip() if token else None)
    try:
        user, _ = authenticate_token(db, raw_token)
        return user
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=exc.message,
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
