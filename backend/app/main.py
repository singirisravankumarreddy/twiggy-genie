"""TwiggyGenie FastAPI entrypoint combining:
- Twiggy Commerce REST API (/api/*)
- Remote MCP Server over Streamable HTTP (/mcp)
- Background order lifecycle simulator
- Automatic dataset seeding on fresh empty DB
"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from starlette.types import ASGIApp, Receive, Scope, Send

import app.models  # noqa: F401 - register all ORM models
from app.agent.provider import active_provider_name
from app.api.auth import auth_router, eval_router
from app.api.cart import cart_router
from app.api.catalog import catalog_router
from app.api.chat import chat_router
from app.api.orders import orders_router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.rate_limit import RateLimitMiddleware
from app.models.catalog import Restaurant
from app.services.dataset_importer import import_dataset
from app.services.simulator import order_simulator_loop
from mcp_server.server import mcp_http_app, mcp_server

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def _ensure_schema_and_seed() -> None:
    """Create tables if needed and auto-import the official dataset when catalog is empty."""
    Base.metadata.create_all(bind=engine)
    settings = get_settings()
    db = SessionLocal()
    try:
        count = db.scalar(select(func.count(Restaurant.id))) or 0
        if count == 0:
            dataset_dir = settings.resolved_dataset_dir
            if (dataset_dir / "restaurants.json").exists():
                report = import_dataset(db, dataset_dir)
                logger.info("Auto-seeded dataset: %s", report)
            else:
                logger.warning("Dataset directory not found at %s; skipping auto-seed.", dataset_dir)
    finally:
        db.close()


class _MCPRouteBypassMiddleware:
    """Route exact /mcp and /mcp/* requests directly to the MCP Streamable HTTP app.

    Avoids FastAPI/Starlette 307 trailing-slash redirects that break MCP POST clients.
    """

    def __init__(self, app: ASGIApp, mcp_app: ASGIApp):
        self.app = app
        self.mcp_app = mcp_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            path = scope.get("path", "")
            if path == "/mcp" or path.startswith("/mcp/"):
                await self.mcp_app(scope, receive, send)
                return
        await self.app(scope, receive, send)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    _ensure_schema_and_seed()

    stop_event = asyncio.Event()
    sim_task = None
    # On Vercel serverless, orders advance lazily on read via advance_active_orders()
    # rather than holding an infinite background loop between requests.
    if settings.enable_order_simulator and settings.app_env != "test" and not os.environ.get("VERCEL"):
        sim_task = asyncio.create_task(order_simulator_loop(stop_event))

    if settings.mcp_enabled:
        async with mcp_server.session_manager.run():
            logger.info("TwiggyGenie MCP server active at /mcp (Streamable HTTP)")
            try:
                yield
            finally:
                stop_event.set()
                if sim_task:
                    sim_task.cancel()
                    try:
                        await sim_task
                    except asyncio.CancelledError:
                        pass
    else:
        try:
            yield
        finally:
            stop_event.set()
            if sim_task:
                sim_task.cancel()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="TwiggyGenie API & MCP Server",
        description=(
            "India AI Open Round 2 — AI-powered food ordering platform exposing "
            "Commerce REST APIs, a Gemini-powered streaming agent, and a remote "
            "Streamable HTTP MCP server at /mcp."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    # CORS (allow Authorization header & MCP-specific headers)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id", "WWW-Authenticate"],
    )
    app.add_middleware(RateLimitMiddleware)

    # REST API routers
    app.include_router(auth_router)
    app.include_router(eval_router)
    app.include_router(catalog_router)
    app.include_router(cart_router)
    app.include_router(orders_router)
    app.include_router(chat_router)

    @app.get("/", tags=["Health"])
    def root() -> dict:
        return {
            "service": "TwiggyGenie",
            "status": "ok",
            "mcp_endpoint": "/mcp",
            "eval_token_endpoint": "/api/eval/token",
            "llm_provider": active_provider_name(),
            "docs": "/docs",
        }

    @app.get("/health", tags=["Health"])
    def health() -> dict:
        db = SessionLocal()
        try:
            rest_count = db.scalar(select(func.count(Restaurant.id))) or 0
        finally:
            db.close()
        return {
            "status": "healthy",
            "restaurants_loaded": rest_count,
            "llm_provider": active_provider_name(),
            "mcp_enabled": settings.mcp_enabled,
        }

    return app


app = create_app()

# Wrap MCP HTTP app with CORS headers so browser-based MCP Inspectors can connect directly.
_outer_mcp_with_cors = CORSMiddleware(
    mcp_http_app,
    allow_origins=get_settings().cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id", "WWW-Authenticate"],
)

# Attach direct /mcp routing inside `app` (no 307 trailing-slash redirect for POST /mcp)
app.add_middleware(_MCPRouteBypassMiddleware, mcp_app=_outer_mcp_with_cors)

# Expose both `app` and `asgi_app` aliases for uvicorn / gunicorn / Render / Railway
asgi_app = app
