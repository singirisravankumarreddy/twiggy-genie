"""Pytest fixtures providing an isolated test database, FastAPI TestClient, and seeded catalog."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Configure isolated test DB BEFORE importing app modules
TEST_DB_PATH = BACKEND_DIR / "test_twiggy_genie.db"
os.environ["APP_ENV"] = "test"
os.environ["ENABLE_ORDER_SIMULATOR"] = "false"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["SECRET_KEY"] = "test-secret-key-for-automated-suite-only-123456"
os.environ["GEMINI_API_KEY"] = ""  # deterministic offline test runs

from app.core.database import Base, SessionLocal, engine  # noqa: E402
import app.models  # noqa: F401, E402
from app.main import app  # noqa: E402
from app.services.dataset_importer import import_dataset  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        report = import_dataset(db, REPO_ROOT / "data")
        assert report["restaurants_imported"] == 120
        assert report["dishes_imported"] == 3000
    finally:
        db.close()
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_eval_token(client: TestClient):
    def _make(diet="veg", allergens=None, city="Bengaluru", budget=500):
        resp = client.post(
            "/api/eval/token",
            json={
                "diet": diet,
                "allergens": allergens or [],
                "city": city,
                "budget": budget,
            },
        )
        assert resp.status_code == 200, resp.text
        token = resp.json()["token"]
        assert token
        return token

    return _make


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
