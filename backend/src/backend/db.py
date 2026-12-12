"""Postgres connection pool and schema bootstrap."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import database_url

_SCHEMA_PATH = Path(__file__).with_name("schema.sql")
_pool: ConnectionPool | None = None


def open_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            database_url(),
            min_size=1,
            max_size=10,
            open=False,
            kwargs={
                "row_factory": dict_row,
                # Fail fast instead of queueing forever behind a leaked lock
                # (for example a reset whose client was killed mid-statement).
                "options": (
                    "-c statement_timeout=20000"
                    " -c idle_in_transaction_session_timeout=60000"
                ),
                "connect_timeout": 10,
            },
        )
        _pool.open(wait=True, timeout=30)
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def get_pool() -> ConnectionPool:
    if _pool is None:
        return open_pool()
    return _pool


@contextmanager
def connection() -> Iterator[Connection]:
    with get_pool().connection() as conn:
        yield conn


def get_conn() -> Iterator[Connection]:
    """FastAPI dependency: one pooled connection per request."""

    with connection() as conn:
        yield conn


def _schema_statements() -> list[str]:
    raw = _SCHEMA_PATH.read_text(encoding="utf-8")
    return [statement.strip() for statement in raw.split(";") if statement.strip()]


def apply_schema() -> None:
    with connection() as conn:
        for statement in _schema_statements():
            conn.execute(statement)
