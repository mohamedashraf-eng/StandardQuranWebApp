import logging
from typing import Annotated, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.repositories.user_repository import UserRepository
from app.models.user import User # Assuming User model is needed for type hint
from app.core.logging import get_logger

# Set up logger for this module
logger = get_logger(__name__)

# --- Setup ---

# Use the full path for consistency, though this is optional based on your API structure
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login") 

# Define the type for the dependency to clean up the function signature
TokenDependency = Annotated[str, Depends(oauth2_scheme)]
DatabaseDependency = Annotated[AsyncSession, Depends(get_db)]

# --- Dependency Function ---

async def get_current_user(
    token: TokenDependency,
    db: DatabaseDependency,
) -> User:
    """
    Dependency function to validate an access token, retrieve the user ID, 
    and fetch the corresponding User object from the database.
    
    Args:
        token: The bearer token provided in the Authorization header.
        db: The asynchronous database session.
        
    Returns:
        The validated User object.
        
    Raises:
        HTTPException: 401 Unauthorized for invalid/expired tokens.
        HTTPException: 404 Not Found if the token points to a non-existent user.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    user_id: Optional[str] = None
    
    try:
        # 1. Decode the token
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"verify_signature": True, "verify_aud": False, "verify_iss": False}
        )
        
        # 2. Extract the subject (user_id)
        user_id = payload.get("sub")
        
        if user_id is None:
            logger.warning("Token payload is missing 'sub' (user_id).")
            raise credentials_exception
            
        logger.debug(f"Token decoded successfully for user_id: {user_id}")
        
    except JWTError as e:
        logger.warning(f"JWT validation failed for token (first 10 chars: {token[:10]}...): {e}")
        raise credentials_exception from e

    # 3. Fetch the user from the database
    try:
        # Note: Instantiate the repo inside the dependency for per-request session use
        user_repo = UserRepository(db) 
        user = await user_repo.get_by_id(int(user_id))
        
        if user is None:
            logger.warning(f"User ID {user_id} from token not found in database.")
            # Use 401 instead of 404 for security: don't reveal if a token is valid for a deleted user
            raise credentials_exception
            
        logger.debug(f"User ID {user.id} retrieved successfully for authenticated request.")
        return user
        
    except ValueError as e:
        logger.error(f"User ID '{user_id}' in token is not a valid integer: {e}")
        raise credentials_exception
    except Exception as e:
        logger.error(f"Database error while fetching user ID {user_id}: {e}", exc_info=True)
        # Generalize the error to avoid leaking DB details
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail="Authentication failed due to an internal server error."
        )