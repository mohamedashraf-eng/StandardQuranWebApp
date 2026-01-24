from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime

from app.models.email_token import EmailToken
from app.core.security import verify_value

class EmailTokenRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, token: EmailToken):
        self.db.add(token)
        await self.db.commit()

    async def get_valid(self, token_hash: str, purpose: str) -> EmailToken | None:
        result = await self.db.execute(
            select(EmailToken).where(
                EmailToken.token_hash == token_hash,
                EmailToken.purpose == purpose,
                EmailToken.used.is_(False),
                EmailToken.expires_at > datetime.utcnow(),
            )
        )

        return result.scalar_one_or_none()
