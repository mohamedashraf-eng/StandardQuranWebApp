from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

from app.core.config import settings


async def check_alembic_version():
    """
    Ensures Alembic is managing the database schema.
    """
    engine = create_async_engine(settings.DATABASE_URL)

    async with engine.connect() as conn:
        result = await conn.execute(
            text(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.tables
                    WHERE table_name = 'alembic_version'
                )
                """
            )
        )
        exists = result.scalar()

    await engine.dispose()

    if not exists:
        raise RuntimeError(
            "Alembic is not initialized. "
            "Run `alembic upgrade head` before starting the app."
        )
    
    return True