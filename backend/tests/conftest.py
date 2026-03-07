"""Pytest konfigurációs fájl — teszt fixtures és adatbázis setup.

Minden teszt egy izolált adatbázis session-ben fut,
a tesztek lefutása után a változások visszagörgetésre kerülnek.
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.db import Base, get_db
from app.main import app


@pytest.fixture(scope="session")
def engine():
    """Teszt adatbázis engine — session szintű fixture."""
    return create_async_engine(
        settings.database_url,
        echo=False,
    )


@pytest_asyncio.fixture(scope="session")
async def setup_database(engine):
    """Adatbázis sémák létrehozása a teszt session elején, törlése végén."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(engine, setup_database):
    """Teszt adatbázis session — minden teszt saját tranzakciót kap.

    A teszt végén a tranzakció visszagörgetésre kerül — nincs adatbázis szennyezés.
    """
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession):
    """FastAPI teszt kliens — az adatbázis dependency-t felülírja a teszt session-nel."""

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()
