
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.core.config import get_settings

def create_database_engine() -> AsyncEngine:
    """Create an asynchronous SQLAlchemy engine."""
    settings = get_settings()

    return create_async_engine(
        settings.database_url,
        echo=settings.debug,
        pool_pre_ping=True,
    )

engine = create_database_engine()

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)

async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Provide a request-scoped database session.

    Roll back failed transactions and always close
    the session when the dependency finishes.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise

async def dispose_database_engine() -> None:
    """Dispose database connections and release pooled resources."""
    await engine.dispose()