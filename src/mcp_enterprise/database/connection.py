"""Async SQLAlchemy engine + session factory.

For the demo we default to SQLite for portability, but any async-capable
driver (asyncpg, aiomysql, aioodbc) works by setting MCP_ENTERPRISE_DB_URL.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

DEFAULT_DB_URL = "sqlite+aiosqlite:///./enterprise.db"

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine, _session_factory
    if _engine is None:
        url = os.getenv("MCP_ENTERPRISE_DB_URL", DEFAULT_DB_URL)
        _engine = create_async_engine(url, echo=False, pool_pre_ping=True)
        _session_factory = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    """Yield a session and roll back on error."""
    get_engine()  # ensure factory is initialised
    assert _session_factory is not None
    async with _session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
