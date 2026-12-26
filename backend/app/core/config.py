"""Application configuration loaded from environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings with safe development defaults."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "development"
    app_name: str = "TwiggyGenie"
    secret_key: str = "dev-only-insecure-secret-key-replace-in-production-0000"
    debug: bool = False
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Database: PostgreSQL in production, SQLite fallback for local dev
    database_url: str = "sqlite:///./twiggy_genie.db"

    # AI Provider
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    openai_compat_base_url: str = "https://api.groq.com/openai/v1"
    openai_compat_api_key: str = ""
    openai_compat_model: str = "llama-3.3-70b-versatile"

    # Order simulator
    enable_order_simulator: bool = True
    simulator_tick_seconds: float = 5.0
    order_step_seconds: int = 20

    # Security & Guardrails
    confirmation_ttl_minutes: int = 15
    high_value_threshold_inr: float = 2000.0
    access_token_ttl_hours: int = 72
    rate_limit_requests_per_minute: int = 120
    auth_rate_limit_per_minute: int = 30

    # Delivery & pricing
    base_delivery_fee_inr: float = 35.0
    free_delivery_above_inr: float = 499.0
    tax_rate: float = 0.05  # 5% GST
    city_travel_speed_kmh: float = 20.0
    rider_pickup_buffer_minutes: int = 4

    # MCP & Public URLs
    public_backend_url: str = "http://localhost:8000"
    mcp_enabled: bool = True

    # Dataset path (auto-resolved relative to repo root if not set)
    dataset_dir: str = Field(default="")

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip() for o in self.allowed_origins.split(",") if o.strip()]
        return origins or ["http://localhost:3000"]

    @property
    def normalized_database_url(self) -> str:
        """Normalize postgres:// URLs from managed hosts to psycopg v3 dialect."""
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+psycopg" not in url and "+asyncpg" not in url:
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        # On Vercel serverless, the project root filesystem is read-only; /tmp is writable
        if url == "sqlite:///./twiggy_genie.db" and os.environ.get("VERCEL"):
            return "sqlite:////tmp/twiggy_genie.db"
        return url

    @property
    def resolved_dataset_dir(self) -> Path:
        if self.dataset_dir:
            return Path(self.dataset_dir)
        # Check backend/data first (bundled inside Vercel Services backend root),
        # then repo-root/data for local dev and Docker.
        candidates = [
            Path(__file__).resolve().parents[2] / "data",
            Path(__file__).resolve().parents[3] / "data",
            Path("/app/data"),
            Path.cwd() / "data",
            Path.cwd().parent / "data",
        ]
        for candidate in candidates:
            if (candidate / "restaurants.json").exists():
                return candidate
        return candidates[0]


@lru_cache
def get_settings() -> Settings:
    return Settings()
