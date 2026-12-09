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