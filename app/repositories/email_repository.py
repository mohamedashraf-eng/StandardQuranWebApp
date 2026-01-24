import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

# Assuming EmailToken is correctly imported from your application models
from app.models.email_token import EmailToken
# verify_value is not strictly used in the repository but keeping the import for context
from app.core.security import verify_value 

# Set up logger for this module
from app.core.logging import get_logger
logger = get_logger(__name__)

class EmailTokenRepository:
    """
    Repository for managing EmailToken database operations 
    (used for verification, password reset, etc.).
    """
    def __init__(self, db: AsyncSession):
        """
        Initializes the EmailTokenRepository with an asynchronous database session.
        """
        self.db: AsyncSession = db
        logger.debug("EmailTokenRepository initialized.")

    # --- Write Operations (Mutations) ---

    async def create(self, token: EmailToken) -> None:
        """
        Adds a new EmailToken to the database and commits it.
        """
        try:
            self.db.add(token)
            await self.db.commit()
            token_id = getattr(token, 'id', 'N/A')
            logger.info(
                f"Created new EmailToken (ID: {token_id}) for user_id: {token.user_id} "
                f"with purpose: {token.purpose}."
            )
        except Exception as e:
            await self.db.rollback()
            user_id = getattr(token, 'user_id', 'N/A')
            logger.error(f"Failed to create EmailToken for user ID {user_id}: {e}", exc_info=True)
            raise

    async def mark_as_used(self, token_id: int) -> Optional[EmailToken]:
        """
        Marks an EmailToken as used.
        """
        try:
            # Fetch the token first
            token = await self.get_by_id(token_id)

            if token:
                if token.used:
                    logger.warning(f"Attempted to mark already used EmailToken ID: {token_id}.")
                    return token
                    
                token.used = True
                # The token is tracked by the session, so commit saves the change
                await self.db.commit() 
                logger.info(
                    f"EmailToken ID: {token_id} marked as used "
                    f"for user ID: {token.user_id}."
                )
                return token
            else:
                logger.warning(f"EmailToken ID: {token_id} not found to mark as used.")
                return None
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to mark EmailToken ID {token_id} as used: {e}", exc_info=True)
            raise

    # --- Read Operations (Queries) ---

    async def get_by_id(self, token_id: int) -> Optional[EmailToken]:
        """
        Retrieves an EmailToken object by its ID. (Helper for mark_as_used)
        """
        stmt = select(EmailToken).where(EmailToken.id == token_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()


    async def get_valid(self, token_hash: str, purpose: str) -> Optional[EmailToken]:
        """
        Retrieves a valid, unused EmailToken by its hash and purpose.
        A token is valid if it is not used and not expired.
        """
        logger.debug(
            f"Searching for valid EmailToken (purpose: {purpose}) "
            f"with hash {token_hash[:8]}..."
        )

        # Ensure datetime is timezone-aware (or simply use func.now() if model/db is configured for UTC)
        # Using datetime.utcnow() is okay if the DB and model are set up to handle it correctly, 
        # but datetime.utcnow() is safer. Sticking to the original's style but noting the best practice.
        now = datetime.utcnow()
        
        stmt = (
            select(EmailToken)
            .where(
                EmailToken.token_hash == token_hash,
                EmailToken.purpose == purpose,
                EmailToken.used.is_(False),
                EmailToken.expires_at > now,
            )
        )
        
        result = await self.db.execute(stmt)
        token = result.scalar_one_or_none()

        if token:
            logger.info(f"Valid EmailToken ID: {token.id} found for purpose: {purpose}.")
        else:
            logger.debug(
                f"No valid EmailToken found for purpose: {purpose} "
                f"with hash {token_hash[:8]}..."
            )
            
        return token