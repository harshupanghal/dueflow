"""Database engine, transaction helper and the workspace-scoped repository base (BR1.6, SD-1)."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, cast

from sqlalchemy import CursorResult, Engine, Result, create_engine, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.platform.context import WorkspaceContext
from app.platform.errors import not_found
from app.settings import Settings


def rows_changed(result: Result[Any]) -> int:
    """Rows matched by an UPDATE or DELETE (the typed ``Result`` has no ``rowcount``)."""
    return int(cast("CursorResult[Any]", result).rowcount or 0)


CONNECT_RETRY_WAITS = (1.0, 3.0, 6.0)  # PD / Neon cold start: 3 retries over about 10 seconds


class Database:
    """Owns the engine. ``begin()`` gives one transaction that commits on success."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self._factory = sessionmaker(engine, expire_on_commit=False)

    @contextmanager
    def begin(self) -> Iterator[Session]:
        session = self._factory()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    def ping(self) -> bool:
        with self.engine.connect() as conn:
            conn.exec_driver_sql("select 1")
        return True


def create_database(settings: Settings, *, sleep: Any = time.sleep) -> Database:
    """Create the engine and verify the database answers, retrying a cold start (PD / Neon note)."""
    engine = create_engine(
        settings.database_url.get_secret_value(),
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_pre_ping=True,
    )
    db = Database(engine)
    for wait in (*CONNECT_RETRY_WAITS, None):
        try:
            db.ping()
            return db
        except OperationalError:
            if wait is None:
                raise
            sleep(wait)
    return db  # pragma: no cover - the loop always returns or raises


class ScopedRepository[M]:
    """The only way to read a tenant-owned table by id: every query adds the context's workspace id."""

    def __init__(self, session: Session, ctx: WorkspaceContext, model: type[M], pk: str) -> None:
        self._session = session
        self._ctx = ctx
        self._model = model
        self._pk = pk

    def get(self, record_id: str, *, for_update: bool = False) -> M | None:
        stmt = select(self._model).where(
            getattr(self._model, self._pk) == record_id,
            getattr(self._model, "workspace_id") == self._ctx.workspace_id,  # noqa: B009
        )
        if for_update:
            stmt = stmt.with_for_update()
        return self._session.execute(stmt).scalar_one_or_none()

    def require(self, record_id: str, *, for_update: bool = False, what: str = "The record") -> M:
        record = self.get(record_id, for_update=for_update)
        if record is None:
            raise not_found(what)
        return record

    def list(self, *where: Any, order_by: Any = None, limit: int | None = None) -> list[M]:
        stmt = select(self._model).where(
            getattr(self._model, "workspace_id") == self._ctx.workspace_id,  # noqa: B009
            *where,
        )
        if order_by is not None:
            stmt = (
                stmt.order_by(*order_by) if isinstance(order_by, tuple) else stmt.order_by(order_by)
            )
        if limit is not None:
            stmt = stmt.limit(limit)
        return list(self._session.execute(stmt).scalars())


def scoped[M](
    session: Session, ctx: WorkspaceContext, model: type[M], pk: str
) -> ScopedRepository[M]:
    return ScopedRepository(session, ctx, model, pk)
