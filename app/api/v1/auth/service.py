from datetime import datetime, timedelta
from fastapi import HTTPException, status

from app.core.security import (
    hash_value,
    verify_value,
    static_hash,
    create_access_token,
    generate_email_token,
)
from app.models.user import User
from app.models.email_token import EmailToken
from app.repositories.user_repository import UserRepository
from app.repositories.email_repository import EmailTokenRepository


class AuthService:
    def __init__(
        self,
        user_repo: UserRepository,
        email_token_repo: EmailTokenRepository,
    ):
        self.user_repo = user_repo
        self.email_token_repo = email_token_repo

    async def register(self, email: str, password: str, full_name: str | None):
        if await self.user_repo.get_by_email(email):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

        user = User(
            email=email,
            hashed_password=hash_value(password),
            full_name=full_name,
        )
        await self.user_repo.create(user)

        token = generate_email_token()
        email_token = EmailToken(
            user_id=user.id,
            token_hash=static_hash(token),
            purpose="verify_email",
            expires_at=datetime.utcnow() + timedelta(hours=24),
        )
        await self.email_token_repo.create(email_token)
        
        return token

    async def verify_email(self, token: str):
        token_hash = static_hash(token)
        record = await self.email_token_repo.get_valid(token_hash, "verify_email")

        if not record:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")

        user = await self.user_repo.get_by_id(record.user_id)
        user.is_email_verified = True
        record.used = True

    async def forgot_password(self, email: str):
        user = await self.user_repo.get_by_email(email)
        if not user:
            return  # Prevent email enumeration

        token = generate_email_token()
        email_token = EmailToken(
            user_id=user.id,
            token_hash=static_hash(token),
            purpose="reset_password",
            expires_at=datetime.utcnow() + timedelta(hours=1),
        )
        await self.email_token_repo.create(email_token)
        return token

    async def reset_password(self, token: str, new_password: str):
        token_hash = static_hash(token)
        record = await self.email_token_repo.get_valid(token_hash, "reset_password")

        if not record:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")

        user = await self.user_repo.get_by_id(record.user_id)
        user.hashed_password = hash_value(new_password)
        record.used = True

    async def login(self, email: str, password: str) -> tuple[str, str]:
        user = await self.user_repo.get_by_email(email)
        if not user or not verify_value(password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        access_token = create_access_token(subject=user.email)
        refresh_token = create_access_token(subject=user.email, expires_delta=timedelta(days=7))

        # TODO: Save them in session storage

        return access_token, refresh_token