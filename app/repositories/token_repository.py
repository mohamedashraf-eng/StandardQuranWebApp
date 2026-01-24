from sqlalchemy.ext.asyncio import AsyncSession

from app.models.refresh_token import RefreshToken


class TokenRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def save(self, token: RefreshToken):
        self.db.add(token)
        await self.db.commit()

    async def revoke(self, token: RefreshToken):
        token.revoked = True
        await self.db.commit()
