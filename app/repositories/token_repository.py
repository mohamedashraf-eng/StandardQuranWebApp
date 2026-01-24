import logging
from typing import Optional

from sqlalchemy import func, select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.refresh_token import RefreshToken 

# Set up logger for this module
from app.core.logging import get_logger
logger = get_logger(__name__)

class TokenRepository:
    """
    Repository for managing RefreshToken database operations.
    """
    def __init__(self, db: AsyncSession):
        """
        Initializes the TokenRepository with an asynchronous database session.
        """
        self.db: AsyncSession = db
        logger.debug("TokenRepository initialized.")

    # --- Write Operations (Mutations) ---

    async def save(self, token: RefreshToken) -> None:
        """
        Adds a new RefreshToken to the session and commits it to the database.
        """
        try:
            self.db.add(token)
            await self.db.commit()
            logger.info(
                f"Saved new token for user_id: {getattr(token, 'user_id', 'N/A')}. "
                f"Hash: {token.token_hash[:8]}..."
            )
        except Exception as e:
            await self.db.rollback()
            logger.error(
                f"Failed to save token with hash {token.token_hash[:8]}...: {e}", 
                exc_info=True
            )
            raise

    async def revoke(self, token: RefreshToken) -> None:
        """
        Marks an existing RefreshToken as revoked and commits the change.
        """
        try:
            token.revoked = True
            # The token should be tracked by the session, so a simple add/commit works
            await self.db.commit() 
            logger.info(
                f"Revoked token with hash {token.token_hash[:8]}... "
                f"for user_id: {getattr(token, 'user_id', 'N/A')}."
            )
        except Exception as e:
            await self.db.rollback()
            logger.error(
                f"Failed to revoke token with hash {token.token_hash[:8]}...: {e}", 
                exc_info=True
            )
            raise

    async def delete_expired_tokens(self) -> int:
        """
        Deletes all expired tokens from the database.
        Returns the number of rows deleted.
        """
        try:
            stmt = delete(RefreshToken).where(RefreshToken.expires_at < func.now())
            result = await self.db.execute(stmt)
            await self.db.commit()
            deleted_count = result.rowcount
            logger.info(f"Deleted {deleted_count} expired refresh tokens.")
            return deleted_count
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error deleting expired tokens: {e}", exc_info=True)
            raise

    async def delete_tokens_for_user(self, user_id: int) -> int:
        """
        Deletes all refresh tokens associated with a specific user ID.
        Returns the number of rows deleted.
        """
        try:
            stmt = delete(RefreshToken).where(RefreshToken.user_id == user_id)
            result = await self.db.execute(stmt)
            await self.db.commit()
            deleted_count = result.rowcount
            logger.info(f"Deleted {deleted_count} refresh tokens for user_id: {user_id}.")
            return deleted_count
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error deleting tokens for user_id {user_id}: {e}", exc_info=True)
            raise

    # --- Read Operations (Queries) ---

    async def get_by_hash(self, token_hash: str) -> Optional[RefreshToken]:
        """
        Retrieves a RefreshToken object by its hash.
        """
        logger.debug(f"Attempting to retrieve token with hash {token_hash[:8]}...")
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        result = await self.db.execute(stmt)
        token = result.scalars().first()
        
        if token:
            logger.debug(f"Token with hash {token_hash[:8]}... found.")
        else:
            logger.debug(f"Token with hash {token_hash[:8]}... not found.")
            
        return token

    async def is_token_revoked(self, token_hash: str) -> bool:
        """
        Checks if a specific token hash corresponds to a revoked token in the database.
        """
        logger.debug(f"Checking if token with hash {token_hash[:8]}... is revoked.")
        
        # Query only the 'revoked' status for efficiency
        stmt = (
            select(RefreshToken.revoked)
            .where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked == True
            )
            .limit(1)
        )
        
        result = await self.db.execute(stmt)
        # scalar_one_or_none() is efficient for single-column check
        is_revoked = result.scalar_one_or_none() is not None 
        
        logger.info(f"Token with hash {token_hash[:8]}... is revoked: {is_revoked}.")
        return is_revoked
    
    async def delete_by_hash(self, token_hash: str) -> int:
        """
        Deletes a refresh token by its hash.
        Returns the number of rows deleted (0 or 1).
        """
        try:
            stmt = delete(RefreshToken).where(RefreshToken.token_hash == token_hash)
            result = await self.db.execute(stmt)
            await self.db.commit()
            deleted_count = result.rowcount
            
            if deleted_count > 0:
                logger.info(f"Deleted token with hash {token_hash[:8]}....")
            else:
                logger.info(f"No token found to delete with hash {token_hash[:8]}....")
                
            return deleted_count
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error deleting token with hash {token_hash[:8]}...: {e}", exc_info=True)
            raise