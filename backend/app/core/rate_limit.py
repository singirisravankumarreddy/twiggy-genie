"""Lightweight sliding-window rate limiter middleware for FastAPI."""

import time
from collections import defaultdict, deque
from threading import Lock
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-IP sliding window limiter protecting auth and public endpoints."""

    def __init__(self, app):
        super().__init__(app)
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        if settings.app_env == "test":
            return await call_next(request)

        path = request.url.path
        if path in {"/health", "/", "/docs", "/openapi.json", "/redoc"}:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        is_auth = path.startswith("/api/auth/login") or path.startswith("/api/auth/register")
        limit = (
            settings.auth_rate_limit_per_minute
            if is_auth
            else settings.rate_limit_requests_per_minute
        )
        bucket_key = f"{client_ip}:{'auth' if is_auth else 'api'}"
        now = time.monotonic()
        window_start = now - 60.0

        with self._lock:
            dq = self._hits[bucket_key]
            while dq and dq[0] < window_start:
                dq.popleft()
            if len(dq) >= limit:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please try again in a minute."},
                    headers={"Retry-After": "60"},
                )
            dq.append(now)

        return await call_next(request)
