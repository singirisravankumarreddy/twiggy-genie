"""Background asyncio order lifecycle simulator."""

from __future__ import annotations

import asyncio
import logging

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.order_service import advance_active_orders

logger = logging.getLogger(__name__)


async def order_simulator_loop(stop_event: asyncio.Event) -> None:
    """Periodically advance active orders through the mandatory lifecycle states."""
    settings = get_settings()
    tick = max(1.0, settings.simulator_tick_seconds)
    logger.info("Order lifecycle simulator started (tick=%.1fs, step=%ds)", tick, settings.order_step_seconds)

    while not stop_event.is_set():
        try:
            db = SessionLocal()
            try:
                advanced = advance_active_orders(db)
                if advanced:
                    logger.debug("Order simulator advanced %d order(s)", advanced)
            finally:
                db.close()
        except Exception as exc:  # pragma: no cover - defensive runtime log
            logger.exception("Order simulator error: %s", exc)

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=tick)
        except asyncio.TimeoutError:
            continue

    logger.info("Order lifecycle simulator stopped")
