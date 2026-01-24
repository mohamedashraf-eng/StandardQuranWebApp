from typing import List, Optional

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

# Assuming User is correctly imported from your application models
from app.models import user
from app.models.user import User

# Set up logger for this module
from app.core.logging import get_logger
logger = get_logger(__name__)

class UserRepository:
    """
    Repository for managing User database operations.
    """
    def __init__(self, db: AsyncSession):
        """
        Initializes the UserRepository with an asynchronous database session.
        """
        self.db: AsyncSession = db
        logger.debug("UserRepository initialized.")

    # --- Read Operations (Queries) ---

    async def get_by_email(self, email: str) -> Optional[User]:
        """
        Retrieves a User object by email address.
        """
        logger.debug(f"Fetching user by email: {email}")
        stmt = select(User).where(User.email == email)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if user:
            logger.debug(f"User found for email: {email}.")
        else:
            logger.debug(f"User not found for email: {email}.")
            
        return user
    
    async def get_by_id(self, user_id: int) -> Optional[User]:
        """
        Retrieves a User object by ID.
        """
        logger.debug(f"Fetching user by ID: {user_id}")
        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
    
    async def list_all(self) -> List[User]:
        """
        Lists all User objects in the database.
        """
        logger.debug("Listing all users.")
        stmt = select(User)
        result = await self.db.execute(stmt)
        return result.scalars().all()
    
    async def list_by_ids(self, user_ids: List[int]) -> List[User]:
        """
        Lists User objects whose IDs are in the provided list.
        """
        logger.debug(f"Listing users by IDs: {user_ids}")
        if not user_ids:
            return []
            
        stmt = select(User).where(User.id.in_(user_ids))
        result = await self.db.execute(stmt)
        return result.scalars().all()

    # --- Write Operations (Mutations) ---

    async def create(self, user: User) -> User:
        """
        Adds a new User object to the database and refreshes it.
        """
        try:
            self.db.add(user)
            await self.db.commit()
            await self.db.refresh(user)
            logger.info(f"Created new user with ID: {user.id} and email: {user.email}")
            return user
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to create user with email {user.email}: {e}", exc_info=True)
            raise

    async def update(self, user: User) -> User:
        """
        Updates an existing User object in the database and refreshes it.
        """
        try:
            self.db.add(user)  # Ensure the object is tracked/merged
            await self.db.commit()
            await self.db.refresh(user)
            logger.info(f"Updated user with ID: {user.id} and email: {user.email}")
            return user
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to update user with ID {user.id}: {e}", exc_info=True)
            raise

    async def update_password(self, user_id: int, new_hashed_password: str) -> User:
        """
        Updates the user's password field and commits the change.
        """
        try:
            user = await self.get_by_id(user_id)
            user.hashed_password = new_hashed_password
            self.db.add(user)
            await self.db.commit()
            await self.db.refresh(user)
            logger.info(f"Password updated for user ID: {user.id}")
            return user
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to update password for user ID {user.id}: {e}", exc_info=True)
            raise

    async def verify_user_email(self, user: User) -> User:  
        """
        Marks the user's email as verified.
        """
        try:
            user.is_email_verified = True
            self.db.add(user)
            await self.db.commit()
            await self.db.refresh(user)
            logger.info(f"Email verified for user ID: {user.id}")
            return user
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to verify email for user ID {user.id}: {e}", exc_info=True)
            raise
        
    async def deactivate_user(self, user: User) -> User:
        """
        Deactivates the user account.
        """
        try:
            user.is_active = False
            self.db.add(user)
            await self.db.commit()
            await self.db.refresh(user)
            logger.info(f"Deactivated user ID: {user.id}")
            return user
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to deactivate user ID {user.id}: {e}", exc_info=True)
            raise

    async def activate_user(self, user: User) -> User:
        """
        Activates the user account.
        """
        try:
            user.is_active = True
            self.db.add(user)
            await self.db.commit()
            await self.db.refresh(user)
            logger.info(f"Activated user ID: {user.id}")
            return user
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to activate user ID {user.id}: {e}", exc_info=True)
            raise
    
    async def deactivate_user_by_id(self, user_id: int) -> Optional[User]:
        """
        Deactivates a user by ID.
        """
        user = await self.get_by_id(user_id)
        if user:
            return await self.deactivate_user(user)
        else:
            logger.warning(f"Attempted to deactivate non-existent user ID: {user_id}")
            return None
        
    async def activate_user_by_id(self, user_id: int) -> Optional[User]:
        """
        Activates a user by ID.
        """
        user = await self.get_by_id(user_id)
        if user:
            return await self.activate_user(user)
        else:
            logger.warning(f"Attempted to activate non-existent user ID: {user_id}")
            return None

    async def update_verification_status(self, user_id: int, is_verified: bool) -> User:
        """
        Updates the user's email verification status.
        """
        try:
            user = await self.get_by_id(user_id)
            user.is_email_verified = is_verified
            self.db.add(user)
            await self.db.commit()
            await self.db.refresh(user)
            logger.info(f"Updated email verification status for user ID: {user.id} to {is_verified}")
            return user
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to update email verification status for user ID {user.id}: {e}", exc_info=True)
            raise

    async def delete(self, user: User) -> None:
        """
        Deletes a specific User object from the database.
        """
        try:
            user_id = user.id if hasattr(user, 'id') else 'N/A'
            user_email = user.email if hasattr(user, 'email') else 'N/A'
            await self.db.delete(user)
            await self.db.commit()
            logger.warning(f"Deleted user with ID: {user_id} and email: {user_email}")
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to delete user with ID {user_id}: {e}", exc_info=True)
            raise

    async def delete_by_id(self, user_id: int) -> int:
        """
        Deletes a user by ID using a Core DELETE statement for efficiency.
        Returns the number of rows deleted (0 or 1).
        """
        try:
            # Using the Core delete construct is generally more efficient than ORM-level fetch-and-delete
            stmt = delete(User).where(User.id == user_id)
            result = await self.db.execute(stmt)
            await self.db.commit()
            deleted_count = result.rowcount
            
            if deleted_count > 0:
                logger.warning(f"Successfully deleted user with ID: {user_id}.")
            else:
                logger.info(f"No user found to delete with ID: {user_id}.")
                
            return deleted_count
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to delete user with ID {user_id}: {e}", exc_info=True)
            raise