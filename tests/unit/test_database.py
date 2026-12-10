from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import (
    AsyncSessionLocal,
    engine,
    get_db_session,
)


def test_database_engine_configuration():
    assert engine.url.drivername == "postgresql+asyncpg"
    assert engine.pool._pre_ping is True


def test_async_session_factory_configuration():
    assert AsyncSessionLocal.kw["expire_on_commit"] is False
    assert AsyncSessionLocal.kw["autoflush"] is False
    assert AsyncSessionLocal.class_ is AsyncSession


async def test_database_session_dependency():
    generator = get_db_session()

    session = await anext(generator)

    try:
        assert isinstance(session, AsyncSession)
        assert session.is_active
    finally:
        await generator.aclose()


from unittest.mock import AsyncMock

import pytest

import src.core.database as database

class FakeSessionContext:
    def __init__(self, session):
        self.session = session
        self.exit = AsyncMock()

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, exc_type, exc, tb):
        await self.exit(exc_type, exc, tb)
        return False

@pytest.mark.asyncio
async def test_session_rolls_back_on_exception(monkeypatch):
    fake_session = AsyncMock()
    context = FakeSessionContext(fake_session)

    monkeypatch.setattr(
        database,
        "AsyncSessionLocal",
        lambda: context,
    )

    generator = database.get_db_session()
    session = await anext(generator)

    assert session is fake_session

    with pytest.raises(RuntimeError, match="Database failure"):
        await generator.athrow(RuntimeError("Database failure"))

    fake_session.rollback.assert_awaited_once()
    context.exit.assert_awaited_once()

@pytest.mark.asyncio
async def test_session_closes_on_normal_completion(monkeypatch):
    fake_session = AsyncMock()
    context = FakeSessionContext(fake_session)

    monkeypatch.setattr(
        database,
        "AsyncSessionLocal",
        lambda: context,
    )

    generator = database.get_db_session()
    session = await anext(generator)

    assert session is fake_session

    await generator.aclose()

    fake_session.rollback.assert_not_awaited()
    context.exit.assert_awaited_once()

@pytest.mark.asyncio
async def test_database_engine_disposal(monkeypatch):
    fake_engine = AsyncMock()

    monkeypatch.setattr(
        database,
        "engine",
        fake_engine,
    )

    await database.dispose_database_engine()

    fake_engine.dispose.assert_awaited_once()        