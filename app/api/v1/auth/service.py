from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, status

from app.core.security import (
    create_refresh_token,
    hash_value,
    verify_value,
    static_hash,
    create_access_token,
    generate_email_token,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.models.email_token import EmailToken
from app.repositories.user_repository import UserRepository
from app.repositories.email_repository import EmailTokenRepository
from app.repositories.token_repository import TokenRepository
from app.core.logging import get_logger
from app.core.config import settings
from fastapi import Response
from typing import Dict

# Initialize logger for this module
logger = get_logger(__name__)

class AuthService:
    def __init__(
        self,
        user_repo: UserRepository,
        email_token_repo: EmailTokenRepository,
        token_repo: TokenRepository,
    ):
        self.user_repo = user_repo
        self.email_token_repo = email_token_repo
        self.token_repo = token_repo

    async def _save_tokens_to_session(self, user_email: int, tokens: Dict[str, str], response: Response) -> None:
        """
        Saves Access and Refresh tokens into secure HTTP-only cookies on the client.
        
        Args:
            user_email: The email of the authenticated user.
            tokens: A dictionary containing 'access_token' and 'refresh_token'.
            response: The FastAPI Response object to attach cookies to.
        """
        # Calculate max_age in seconds for cookies

        # 1. Access Token (Short-lived, often returned in body, but can be a cookie)
        access_max_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        
        # 2. Refresh Token (Long-lived, must be secure)
        refresh_max_age = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60

        user_id = user_email

        try:
            # --- Set Access Token Cookie ---
            response.set_cookie(
                key="access_token",
                value=tokens["access_token"],
                max_age=access_max_age,
                expires=access_max_age,
                httponly=True,  # Recommended: Prevent client-side JS access
                secure=settings.ENVIRONMENT == "production", # Use Secure in production
                samesite="lax", # Allows cookie to be sent with top-level navigations
                # domain=settings.FRONTEND_DOMAIN # Uncomment if cross-domain/sub-domain needed
            )
            logger.info(f"Access token set in cookie for user ID {user_id}. Expires in {access_max_age}s.")

            # --- Set Refresh Token Cookie (CRITICAL for security) ---
            response.set_cookie(
                key="refresh_token",
                value=tokens["refresh_token"],
                max_age=refresh_max_age,
                expires=refresh_max_age,
                httponly=True,  # REQUIRED: Must be HTTP-only
                secure=settings.ENVIRONMENT == "production", # REQUIRED: Must be Secure in production
                samesite="strict", # Recommended: Strict SameSite policy for maximum defense
                # domain=settings.FRONTEND_DOMAIN # Uncomment if cross-domain/sub-domain needed
            )
            logger.info(f"Refresh token set in secure cookie for user ID {user_id}. Expires in {refresh_max_age}s.")

        except KeyError:
            logger.error(f"Missing 'access_token' or 'refresh_token' in the tokens dictionary for user ID {user_id}.")
            # Depending on error handling policy, you might raise an HTTPException here
            raise ValueError("Tokens dictionary is missing required keys.")
        except Exception as e:
            logger.error(f"Error setting cookies for user ID {user_id}: {e}", exc_info=True)
            raise

        # The function now successfully stores the tokens in HTTP-only cookies
        # attached to the response object.

    async def _clear_tokens_from_session(self, response: Response) -> None:
        """
        Clears the Access and Refresh tokens from the client's cookies.
        """
        response.delete_cookie(key="access_token", httponly=True, secure=settings.ENVIRONMENT == "production")
        response.delete_cookie(key="refresh_token", httponly=True, secure=settings.ENVIRONMENT == "production", samesite="strict")
        logger.info("Access and Refresh token cookies cleared.")
        
    async def register(self, email: str, password: str, full_name: str | None):
        logger.info(f"Registration attempt for email: {email}")
        
        existing_user = await self.user_repo.get_by_email(email)
        if existing_user:
            logger.warning(f"Registration failed: Email {email} is already registered.")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, 
                detail="Email already registered"
            )

        try:
            user = await self.user_repo.create(User(
                email=email,
                hashed_password=hash_value(password),
                full_name=full_name,
                is_email_verified=False
            ))
            logger.info(f"User created successfully: ID {user.id}")

            token = generate_email_token()
            await self.email_token_repo.create(EmailToken(
                user_id=user.id,
                token_hash=static_hash(token),
                purpose="verify_email",
                expires_at=datetime.utcnow() + timedelta(hours=24),
            ))
            
            logger.info(f"Verification email token generated for User ID {user.id}")
            return token
            
        except Exception as e:
            logger.error(f"Unexpected error during registration for {email}: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An internal error occurred during registration"
            )

    async def verify_email(self, token: str):
        logger.info("Email verification attempt started.")
        token_hash = static_hash(token)
        record = await self.email_token_repo.get_valid(token_hash, "verify_email")

        if not record:
            logger.warning("Email verification failed: Invalid or expired token.")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, 
                detail="Invalid or expired verification token"
            )

        await self.user_repo.update_verification_status(record.user_id, True)
        await self.email_token_repo.mark_as_used(record.id)
        
        logger.info(f"Email verified successfully for User ID: {record.user_id}")

    async def login(self, email: str, password: str) -> tuple[str, str]:
        logger.info(f"Login attempt for email: {email}")
        user = await self.user_repo.get_by_email(email)
        
        # Check if user exists and has a password (filters out OAuth-only accounts)
        if not user or not user.hashed_password or not verify_value(password, user.hashed_password):
            logger.warning(f"Failed login attempt for email: {email}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, 
                detail="Invalid email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        subject = str(user.id)
        access_token = create_access_token(subject=subject)
        refresh_token = create_refresh_token(subject=subject)
    
        try:
            await self.token_repo.save(RefreshToken(
                user_id=user.id,
                token_hash=static_hash(refresh_token),
                expires_at=datetime.utcnow() + timedelta(days=7),
            ))
            logger.info(f"User ID {user.id} logged in successfully. Refresh token stored.")
        except Exception as e:
            logger.error(f"Failed to save refresh token for User ID {user.id}: {str(e)}")
            # We still allow the login if the access token was created, 
            # or you can raise an error here depending on policy.
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An internal error occurred during login"
            )
        return access_token, refresh_token

    async def reset_password(self, token: str, new_password: str):
        logger.info("Password reset attempt started.")
        token_hash = static_hash(token)
        record = await self.email_token_repo.get_valid(token_hash, "reset_password")

        if not record:
            logger.warning("Password reset failed: Invalid or expired token.")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, 
                detail="Invalid or expired reset token"
            )

        await self.user_repo.update_password(record.user_id, hash_value(new_password))
        await self.email_token_repo.mark_as_used(record.id)
        
        logger.info(f"Password reset successful for User ID: {record.user_id}")

    async def forgot_password(self, email: str) -> str:
        logger.info(f"Password reset requested for email: {email}")
        user = await self.user_repo.get_by_email(email)
        
        if not user:
            logger.warning(f"Password reset failed: No user found with email {email}.")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, 
                detail="User with this email does not exist"
            )

        token = generate_email_token()
        await self.email_token_repo.create(EmailToken(
            user_id=user.id,
            token_hash=static_hash(token),
            purpose="reset_password",
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        
        logger.info(f"Password reset token generated for User ID {user.id}")
        return token
    
    async def cleanup_expired_tokens(self):
        """Cleans up expired refresh tokens from the database."""
        try:
            deleted_count = await self.token_repo.delete_expired_tokens()
            logger.info(f"Cleanup complete: {deleted_count} expired tokens removed.")
        except Exception as e:
            logger.error(f"Error during cleanup of expired tokens: {str(e)}")
            # Depending on requirements, you might want to raise an exception here

    async def refresh_access_token(self, refresh_token: str) -> str:
        """Generates a new access token using a valid refresh token."""
        token_hash = static_hash(refresh_token)
        record = await self.token_repo.get_by_hash(token_hash)

        if not record or record.expires_at < datetime.utcnow():
            logger.warning("Access token refresh failed: Invalid or expired refresh token.")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token",
                headers={"WWW-Authenticate": "Bearer"},
            )

        access_token = create_access_token(subject=str(record.user_id))
        logger.info(f"Access token refreshed for User ID: {record.user_id}")
        return access_token
    
    async def logout(self, refresh_token: str):
        """Standardized logout to revoke a refresh token."""
        token_hash = static_hash(refresh_token)
        try:
            await self.token_repo.delete_by_hash(token_hash)
            logger.info("User logged out and refresh token revoked.")
        except Exception as e:
            logger.error(f"Error during logout: {str(e)}")
            # Even if it fails, we treat it as logged out for the user