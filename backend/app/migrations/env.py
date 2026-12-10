"""Alembic environment. Migrations are run by an explicit command, never at app start (RD-3).

Each Unit adds its own migration files under ``versions/``; nobody edits another Unit's migration.
"""

from __future__ import annotations

import os

from alembic import context
from sqlalchemy import create_engine, pool

from app.platform.reply_models import Reply
from app.settings import normalise_database_url

config = context.config
target_metadata = Reply.metadata


def _url() -> str:
    raw = os.environ.get("DATABASE_URL", "")
    if not raw:
        raise RuntimeError("DATABASE_URL is not set")
    return normalise_database_url(raw)


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = create_engine(_url(), poolclass=pool.NullPool)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
