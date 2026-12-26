"""Password hashing and bearer token utilities.

Raw bearer tokens are never stored in the database; only SHA-256 digests are persisted.
"""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt

from app.core.config import get_settings


def utcnow() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Ensure datetimes returned by SQLite (naive) are treated as UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt with a random salt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def generate_bearer_token(prefix: str = "tg") -> str:
    """Generate a high-entropy opaque bearer token."""
    raw = secrets.token_urlsafe(32)
    return f"{prefix}_{raw}"


def hash_token(raw_token: str) -> str:
    """Hash a bearer token with SHA-256 keyed by app secret for storage/lookup."""
    secret = get_settings().secret_key.encode("utf-8")
    return hmac.new(secret, raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def token_expiry(hours: int | None = None) -> datetime:
    ttl = hours if hours is not None else get_settings().access_token_ttl_hours
    return utcnow() + timedelta(hours=ttl)
