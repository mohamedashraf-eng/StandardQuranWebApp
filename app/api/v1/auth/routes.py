from fastapi import APIRouter, APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.auth.schemas import (
    RegisterRequest,
    LoginRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.api.v1.auth.service import AuthService
from app.db.session import get_db
from app.repositories.user_repository import UserRepository
from app.repositories.email_repository import EmailTokenRepository

auth_router = APIRouter(
    responses={status.HTTP_404_NOT_FOUND: {"description": "Resource not found"}}
)


@auth_router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(
        UserRepository(db),
        EmailTokenRepository(db),
    )
    token = await service.register(data.email, data.password, data.full_name)
    return {"message": "Verification email sent", "token_debug": token}


@auth_router.post("/verify-email")
async def verify_email(data: VerifyEmailRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(
        UserRepository(db),
        EmailTokenRepository(db),
    )
    await service.verify_email(data.token)
    return {"message": "Email verified successfully"}


@auth_router.post("/forgot-password")
async def forgot_password(
    data: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(
        UserRepository(db),
        EmailTokenRepository(db),
    )
    token = await service.forgot_password(data.email)
    return {"message": "Password reset email sent", "token_debug": token}


@auth_router.post("/reset-password")
async def reset_password(
    data: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(
        UserRepository(db),
        EmailTokenRepository(db),
    )
    await service.reset_password(data.token, data.new_password)
    return {"message": "Password updated successfully"}


@auth_router.post("/login")
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    service = AuthService(
        UserRepository(db),
        EmailTokenRepository(db),
    )
    tokens = await service.login(data.email, data.password)
    return {
        "access_token": tokens[0],
        "refresh_token": tokens[1],
        # "token_type": "bearer",
    }