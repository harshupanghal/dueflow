"""Shared fixtures for the U1 tests.

Database tests run on the Docker PostgreSQL (port 5433, ``infra/docker-compose.test.yml``). The
database is never mocked. Each test module gets a clean schema (``clean_schema``) and, for most,
the migrated schema (``migrated_db``).
"""

from __future__ import annotations

import base64
import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text

from app.platform.db import Database
from app.settings import Settings, load_settings

BACKEND_ROOT = Path(__file__).resolve().parents[2]
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://dueflow:dueflow-test-only@localhost:5433/dueflow_test",
)
TEST_FILE_KEY = base64.b64encode(bytes(range(32))).decode()
TEST_FILE_KEY_2 = base64.b64encode(bytes(range(32, 64))).decode()


def make_test_env(tmp_path: Path) -> dict[str, str]:
    return {
        "DATABASE_URL": TEST_DATABASE_URL,
        "ENVIRONMENT": "local",
        "SESSION_SECRET": "test-session-secret-not-for-real-use",
        "FILE_KEY_CURRENT": "k1",
        "FILE_KEY_k1": TEST_FILE_KEY,
        "FILE_KEY_k2": TEST_FILE_KEY_2,
        "DOCUMENT_ROOT": str(tmp_path / "documents"),
        "MAILBOX_ROOT": str(tmp_path / "mailbox"),
        "APP_ORIGIN": "http://localhost:5173",
    }


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return load_settings(make_test_env(tmp_path))


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    eng = create_engine(TEST_DATABASE_URL, pool_size=10, max_overflow=20)
    try:
        with eng.connect() as conn:
            conn.exec_driver_sql("select 1")
    except Exception as exc:  # pragma: no cover - environment prerequisite
        pytest.fail(
            "The test database is not reachable on port 5433. Start it with: "
            f"docker compose -f infra/docker-compose.test.yml up -d --wait ({exc})"
        )
    yield eng
    eng.dispose()


def reset_schema(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("drop schema public cascade"))
        conn.execute(text("create schema public"))


def alembic_config(engine: Engine | None = None) -> Config:
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "app" / "migrations"))
    return cfg


@pytest.fixture(scope="module")
def clean_schema(engine: Engine) -> Engine:
    """A database with an empty public schema (no tables)."""
    reset_schema(engine)
    return engine


@pytest.fixture(scope="module")
def migrated_db(engine: Engine) -> Database:
    """A database migrated to head by Alembic, clean for this test module."""
    reset_schema(engine)
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    command.upgrade(alembic_config(), "head")
    return Database(engine)
