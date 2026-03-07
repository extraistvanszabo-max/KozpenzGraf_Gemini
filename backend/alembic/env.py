"""Alembic migrációs környezet konfiguráció.

Async SQLAlchemy engine-t használ a migrációkhoz.
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.config import settings
from app.models import Base  # noqa: F401 — összes model importálása a metadata-ba

# Alembic Config objektum, amely az alembic.ini fájlhoz biztosít hozzáférést
config = context.config

# Python logging beállítása az alembic.ini logolási konfig alapján
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# SQLAlchemy metadata — az összes model metadatáját tartalmazza
target_metadata = Base.metadata

# Az adatbázis URL felülírása az alkalmazás konfigurációjából
config.set_main_option("sqlalchemy.url", settings.database_url_sync)


def run_migrations_offline() -> None:
    """Migráció futtatása offline módban (kapcsolat nélkül).

    Az URL-t közvetlenül a konfigurációból olvassa, nem hoz létre Engine-t.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Tényleges migráció futtatása a megadott kapcsolaton."""
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Async motor létrehozása és migráció futtatása."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Migráció futtatása online módban (aktív kapcsolattal)."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
