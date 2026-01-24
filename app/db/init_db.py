import logging
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from app.core.config import settings

from app.core.logging import get_logger
logger = get_logger(__name__)

async def create_database_if_not_exists():
    """
    Creates the PostgreSQL database if it does not exist.
    """
    try:
        # 1. Parse the DATABASE_URL to separate DB name from the base URL
        # Example: postgresql+asyncpg://user:pass@host/dbname
        if not settings.DATABASE_URL:
             logger.error("DATABASE_URL is not set.")
             return

        url_str = str(settings.DATABASE_URL)
        
        # Split off the database name
        if "/" in url_str:
            base_url, db_name = url_str.rsplit("/", 1)
        else:
            # Fallback if URL is malformed
            logger.error("Invalid DATABASE_URL format.")
            return

        # 2. Connect to the default 'postgres' database to perform administrative tasks
        admin_db_url = f"{base_url}/postgres"
        
        # isolation_level="AUTOCOMMIT" is required to create databases
        engine = create_async_engine(admin_db_url, isolation_level="AUTOCOMMIT")

        async with engine.connect() as conn:
            # 3. Check if database exists
            result = await conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": db_name},
            )
            exists = result.scalar()

            # 4. Create if not exists
            if not exists:
                logger.info(f"Database '{db_name}' does not exist. Creating...")
                # Parameters cannot be used for database names in CREATE DATABASE
                await conn.execute(text(f'CREATE DATABASE "{db_name}"'))
                logger.info(f"Database '{db_name}' created successfully.")
            else:
                logger.info(f"Database '{db_name}' already exists.")

        await engine.dispose()

    except Exception as e:
        logger.error(f"Error checking/creating database: {e}")
        # We generally want to bubble this up so the app fails if DB is unreachable
        raise e