from fastapi import HTTPException
from datetime import datetime, timedelta
from app.models.user import User
from app.models.oauth_account import OAuthAccount
from app.repositories.user_repository import UserRepository
from app.repositories.oauth_repository import OAuthRepository
from app.core.security import create_access_token


class OAuthService:
    def __init__(
        self,
        user_repo: UserRepository,
        oauth_repo: OAuthRepository,
    ):
        self.user_repo = user_repo
        self.oauth_repo = oauth_repo

    async def handle_oauth_login(
        self,
        provider: str,
        provider_account_id: str,
        email: str,
        full_name: str | None,
    ):
        oauth_account = await self.oauth_repo.get_by_provider_account(
            provider, provider_account_id
        )

        if oauth_account:
            user = await self.user_repo.get_by_id(oauth_account.user_id)
        else:
            user = await self.user_repo.get_by_email(email)
            if not user:
                user = await self.user_repo.create(
                    User(
                        email=email,
                        full_name=full_name,
                        hashed_password="",  # OAuth-only account
                        is_email_verified=True,
                    )
                )

            await self.oauth_repo.create(
                OAuthAccount(
                    user_id=user.id,
                    provider=provider,
                    provider_account_id=provider_account_id,
                )
            )

        access = create_access_token(str(user.id))
        refresh = create_access_token(subject=str(user.id), expires_delta=timedelta(days=7))
        return access, refresh
