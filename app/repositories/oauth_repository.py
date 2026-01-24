from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.oauth_account import OAuthAccount


class OAuthRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_provider_account(
        self, provider: str, provider_account_id: str
    ) -> OAuthAccount | None:
        result = await self.db.execute(
            select(OAuthAccount).where(
                OAuthAccount.provider == provider,
                OAuthAccount.provider_account_id == provider_account_id,
            )
        )
        return result.scalar_one_or_none()

    async def create(self, oauth_account: OAuthAccount):
        self.db.add(oauth_account)
        await self.db.commit()
