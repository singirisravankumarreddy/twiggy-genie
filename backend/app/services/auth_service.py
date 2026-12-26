"""Authentication, user profiles, token issuance, and mandatory eval user factory."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import CITY_COORDINATES, DEFAULT_CITY, normalize_allergens, normalize_city, normalize_diet
from app.core.security import (
    ensure_utc,
    generate_bearer_token,
    hash_password,
    hash_token,
    token_expiry,
    utcnow,
    verify_password,
)
from app.models.user import AuthToken, User
from app.schemas.auth import EvalTokenRequest, ProfileUpdateRequest, RegisterRequest


class AuthError(ValueError):
    def __init__(self, message: str, status_code: int = 401):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _city_coords(city: str) -> tuple[float, float]:
    canonical = normalize_city(city)
    return CITY_COORDINATES.get(canonical, CITY_COORDINATES[DEFAULT_CITY])


def issue_token(
    db: Session,
    user: User,
    label: str = "session",
    prefix: str = "tg",
    ttl_hours: int | None = None,
) -> tuple[str, AuthToken]:
    """Create and persist a hashed bearer token, returning (raw_token, token_row)."""
    raw_token = generate_bearer_token(prefix=prefix)
    token_row = AuthToken(
        id=str(uuid.uuid4()),
        user_id=user.id,
        token_hash=hash_token(raw_token),
        token_prefix=raw_token[:10],
        label=label,
        expires_at=token_expiry(ttl_hours),
    )
    db.add(token_row)
    db.commit()
    db.refresh(token_row)
    return raw_token, token_row


def register_user(db: Session, payload: RegisterRequest) -> tuple[User, str, AuthToken]:
    email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise AuthError("An account with this email already exists.", status_code=409)

    city = normalize_city(payload.city)
    lat, lng = _city_coords(city)
    address = payload.address.strip() or f"Central {city}"

    user = User(
        id=str(uuid.uuid4()),
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        city=city,
        address=address,
        lat=lat,
        lng=lng,
        diet=normalize_diet(payload.diet),
        allergens=normalize_allergens(payload.allergens),
        default_budget=float(payload.default_budget),
        is_eval_user=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    raw_token, token_row = issue_token(db, user, label="web-session")
    return user, raw_token, token_row


def login_user(db: Session, email: str, password: str) -> tuple[User, str, AuthToken]:
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if not user or not verify_password(password, user.password_hash):
        raise AuthError("Invalid email or password.", status_code=401)

    raw_token, token_row = issue_token(db, user, label="web-session")
    return user, raw_token, token_row


def create_eval_user_and_token(db: Session, payload: EvalTokenRequest) -> tuple[User, str]:
    """Mandatory POST /api/eval/token handler: create a fresh isolated user + token."""
    short_id = uuid.uuid4().hex[:10]
    city = normalize_city(payload.city)
    lat, lng = _city_coords(city)

    user = User(
        id=str(uuid.uuid4()),
        full_name=(payload.name or f"Eval User {short_id}").strip(),
        email=f"eval_{short_id}@eval.twiggygenie.local",
        password_hash=hash_password(uuid.uuid4().hex + uuid.uuid4().hex),
        city=city,
        address=(payload.address or f"MG Road, {city}").strip(),
        lat=lat,
        lng=lng,
        diet=normalize_diet(payload.diet),
        allergens=normalize_allergens(payload.allergens),
        default_budget=float(payload.budget),
        is_eval_user=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    raw_token, _ = issue_token(db, user, label="eval-token", prefix="tge", ttl_hours=72)
    return user, raw_token


def authenticate_token(db: Session, raw_token: str | None) -> tuple[User, AuthToken]:
    """Validate a raw bearer token against hashed tokens in the DB."""
    if not raw_token or not raw_token.strip():
        raise AuthError("Missing bearer authentication token.", status_code=401)

    cleaned = raw_token.strip()
    digest = hash_token(cleaned)
    token_row = db.scalar(select(AuthToken).where(AuthToken.token_hash == digest))
    if not token_row or token_row.revoked_at is not None:
        raise AuthError("Invalid or revoked authentication token.", status_code=401)

    now = utcnow()
    expires_at = ensure_utc(token_row.expires_at)
    if expires_at is not None and expires_at < now:
        raise AuthError("Authentication token has expired.", status_code=401)

    user = db.get(User, token_row.user_id)
    if not user:
        raise AuthError("User account not found.", status_code=401)

    # Throttle last_used_at writes to avoid excessive writes on high-frequency MCP calls
    last_used = ensure_utc(token_row.last_used_at)
    if last_used is None or (now - last_used) > timedelta(seconds=30):
        token_row.last_used_at = now
        db.commit()

    return user, token_row


def revoke_token(db: Session, token_row: AuthToken) -> None:
    token_row.revoked_at = utcnow()
    db.commit()


def update_profile(db: Session, user: User, payload: ProfileUpdateRequest) -> User:
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.city is not None:
        new_city = normalize_city(payload.city)
        if new_city != user.city and payload.lat is None and payload.lng is None:
            user.lat, user.lng = _city_coords(new_city)
        user.city = new_city
    if payload.address is not None:
        user.address = payload.address.strip()
    if payload.lat is not None:
        user.lat = float(payload.lat)
    if payload.lng is not None:
        user.lng = float(payload.lng)
    if payload.diet is not None:
        user.diet = normalize_diet(payload.diet)
    if payload.allergens is not None:
        user.allergens = normalize_allergens(payload.allergens)
    if payload.default_budget is not None:
        user.default_budget = float(payload.default_budget)
    if payload.preferred_language is not None:
        user.preferred_language = payload.preferred_language.strip()[:20]
    if payload.voice_enabled is not None:
        user.voice_enabled = bool(payload.voice_enabled)

    db.commit()
    db.refresh(user)
    return user


def list_user_tokens(db: Session, user: User) -> list[AuthToken]:
    stmt = (
        select(AuthToken)
        .where(AuthToken.user_id == user.id, AuthToken.revoked_at.is_(None))
        .order_by(AuthToken.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def revoke_user_token_by_id(db: Session, user: User, token_id: str) -> bool:
    token_row = db.scalar(
        select(AuthToken).where(
            AuthToken.id == token_id,
            AuthToken.user_id == user.id,
            AuthToken.revoked_at.is_(None),
        )
    )
    if not token_row:
        return False
    token_row.revoked_at = utcnow()
    db.commit()
    return True
