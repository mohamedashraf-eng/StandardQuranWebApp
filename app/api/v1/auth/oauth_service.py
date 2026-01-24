import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from app.models.user import User
from app.models.oauth_account import OAuthAccount
from app.models.refresh_token import RefreshToken
from app.repositories.token_repository import TokenRepository
from app.repositories.user_repository import UserRepository
from app.repositories.oauth_repository import OAuthRepository
from app.core.security import create_access_token, create_refresh_token, static_hash
from app.core.config import settings # Assuming settings is needed for token expiration config

# Set up logger for this module
from app.core.logging import get_logger
logger = get_logger(__name__)

class OAuthService:
    """
    Service layer for handling OAuth authentication and user/token management.
    """
    def __init__(
        self,
        user_repo: UserRepository,
        oauth_repo: OAuthRepository,
        token_repo: TokenRepository,
    ):
        """
        Initializes the OAuthService with necessary repository dependencies.
        """
        self.user_repo = user_repo
        self.oauth_repo = oauth_repo
        self.token_repo = token_repo
        logger.debug("OAuthService initialized with repositories.")

    async def _get_or_create_user(
        self, 
        email: str, 
        full_name: Optional[str]
    ) -> User:
        """
        Tries to find a user by email, and creates a new user if not found.
        """
        user = await self.user_repo.get_by_email(email)
        
        if not user:
            logger.info(f"User not found for email {email}. Creating new user via OAuth.")
            user = await self.user_repo.create(
                User(
                    email=email,
                    full_name=full_name,
                    # No password required for OAuth-only user
                    hashed_password=None, 
                    # OAuth providers verify the email, so we trust it
                    is_email_verified=True, 
                )
            )
            logger.info(f"New user created with ID: {user.id}.")
        else:
            logger.debug(f"Existing user (ID: {user.id}) found for email: {email}.")
            
        return user

    async def _create_oauth_link(
        self, 
        user_id: int, 
        provider: str, 
        provider_account_id: str
    ) -> OAuthAccount:
        """
        Creates a new OAuthAccount link for an existing user.
        """
        oauth_account = OAuthAccount(
            user_id=user_id,
            provider=provider,
            provider_account_id=provider_account_id,
        )
        await self.oauth_repo.create(oauth_account)
        logger.info(
            f"Created new OAuth link for user ID {user_id} "
            f"with provider {provider} and account ID {provider_account_id}."
        )
        return oauth_account

    async def _generate_and_save_tokens(self, user_id: int) -> Tuple[str, str]:
        """
        Generates new Access and Refresh tokens, saves the refresh token hash, 
        and deletes old tokens for the user.
        """
        subject = str(user_id)
        access_token = create_access_token(subject=subject)
        refresh_token = create_refresh_token(subject=subject)
        refresh_token_hash = static_hash(refresh_token)

        # Use the configured refresh token expiration from settings, if available
        # Defaulting to 7 days if not explicitly configured in the original code,
        # but using the setting here for correctness based on the security file.
        expires_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS) 

        # 1. Cleanup old refresh tokens for this user
        deleted_count = await self.token_repo.delete_tokens_for_user(user_id)
        logger.debug(f"Deleted {deleted_count} old refresh tokens for user ID: {user_id}.")

        # 2. Save the new refresh token hash
        await self.token_repo.save(
            RefreshToken(
                user_id=user_id,
                token_hash=refresh_token_hash,
                expires_at=datetime.utcnow() + expires_delta,
            )
        )
        logger.info(f"Saved new refresh token hash for user ID: {user_id}.")

        return access_token, refresh_token


    async def handle_oauth_login(
        self,
        provider: str,
        provider_account_id: str,
        email: str,
        full_name: Optional[str],
    ) -> Tuple[str, str]:
        """
        Handles the full OAuth login flow: 
        1. Finds or creates the OAuthAccount.
        2. Finds or creates the local User.
        3. Generates and saves new tokens.
        
        Returns the access token and refresh token.
        """
        logger.info(f"Starting OAuth login for provider: {provider}, email: {email}.")
        
        # 1. Try to find the account by provider ID
        oauth_account = await self.oauth_repo.get_by_provider_account(
            provider, provider_account_id
        )

        if oauth_account:
            # Account found, retrieve the linked user
            user = await self.user_repo.get_by_id(oauth_account.user_id)
            if not user:
                # Should not happen if data integrity is maintained
                logger.error(
                    f"OAuthAccount found (ID: {oauth_account.id}) but linked user "
                    f"ID {oauth_account.user_id} is missing! This is a data error."
                )
                # Depending on business logic, one might raise an error or attempt cleanup
                raise Exception("Linked user not found for OAuth account.")
            
            logger.info(f"Existing OAuth account found. User ID: {user.id}")
            
        else:
            # 2. Link to existing user by email or create new one
            user = await self._get_or_create_user(email, full_name)

            # 3. Create the OAuth link
            await self._create_oauth_link(user.id, provider, provider_account_id)

        # 4. Generate Tokens & Cleanup old ones
        access_token, refresh_token = await self._generate_and_save_tokens(user.id)
        
        logger.info(f"OAuth login successful for user ID: {user.id}.")

        return access_token, refresh_token