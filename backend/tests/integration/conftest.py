"""Integration tests run the real app against a real PostgreSQL database.

Set TEST_DATABASE_URL to a database that may be wiped, e.g.
    postgresql+psycopg://jobpilot:jobpilot@localhost:5432/jobpilot_test
`scripts/test-backend.sh` (or `make test`) creates it for you via Docker Compose.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

TEST_DB = os.environ["TEST_DATABASE_URL"]  # tests/conftest.py skips this folder when unset

# Must happen before the app (and its engine) is imported.
os.environ["DATABASE_URL"] = TEST_DB
os.environ["ALEMBIC_DATABASE_URL"] = TEST_DB
os.environ["ENVIRONMENT"] = "development"  # mounts the /dev sample-data routes under test
os.environ["LOG_JSON"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["ALLOW_REGISTRATION"] = "false"
os.environ["GOOGLE_CLIENT_ID"] = ""
os.environ["GOOGLE_CLIENT_SECRET"] = ""
os.environ["LLM_PROVIDER"] = ""
os.environ["LLM_API_KEY"] = ""

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[2]
PASSWORD = "Job-Pilot-2026"
KEEP_TABLES = {"job_sources", "alembic_version"}


def alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return cfg


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(TEST_DB, future=True)
    with eng.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config(), "head")
    yield eng
    eng.dispose()


@pytest.fixture(autouse=True)
def clean_db(engine):
    with engine.begin() as conn:
        tables = [r[0] for r in conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))]
        wipe = [t for t in tables if t not in KEEP_TABLES]
        if wipe:
            conn.execute(text("TRUNCATE " + ", ".join(f'"{t}"' for t in wipe) + " RESTART IDENTITY CASCADE"))
    from app.api.deps import login_limiter

    login_limiter.reset()
    yield


@pytest.fixture()
def client(engine):
    from app.main import app

    with TestClient(app) as c:
        yield c


def csrf_headers(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("jobpilot_csrf", "")}


@pytest.fixture()
def auth_client(client):
    """A client signed in as the owner account, with the CSRF header pre-set."""
    r = client.post("/api/v1/auth/register", json={"email": "owner@example.com", "full_name": "Owner Person", "password": PASSWORD})
    assert r.status_code == 201, r.text
    client.headers.update(csrf_headers(client))
    return client
