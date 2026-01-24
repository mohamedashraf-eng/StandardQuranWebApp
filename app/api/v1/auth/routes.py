from fastapi import APIRouter, Depends, status, Response, Cookie 
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated

# Schemas
from app.api.v1.auth.schemas import (
    RegisterRequest,
    LoginRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
# Service
from app.api.v1.auth.service import AuthService
# Database/Dependencies
from app.db.session import get_db
# Repositories
from app.repositories.user_repository import UserRepository
from app.repositories.email_repository import EmailTokenRepository
from app.repositories.token_repository import TokenRepository

# --- Dependency Injection for AuthService ---

def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    """
    Dependency function that instantiates AuthService with all its required repositories.
    """
    user_repo = UserRepository(db)
    email_repo = EmailTokenRepository(db)
    token_repo = TokenRepository(db)
    
    # Instantiate and return the service layer
    return AuthService(user_repo, email_repo, token_repo)

# Define the type for better readability in endpoint function signatures
AuthServiceDependency = Annotated[AuthService, Depends(get_auth_service)]

# --- Router Setup ---

auth_router = APIRouter()

# --- Endpoint Definitions ---

@auth_router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    data: RegisterRequest, 
    service: AuthServiceDependency
):
    """
    Registers a new user and sends a verification email.
    """
    # Note: In a real app, the `token_debug` should NOT be returned in a successful response.
    # It's included here only because the original code did.
    token = await service.register(data.email, data.password, data.full_name)
    return {"message": "Verification email sent", "token_debug": token}


@auth_router.post("/verify-email")
async def verify_email(
    data: VerifyEmailRequest, 
    service: AuthServiceDependency
):
    """
    Verifies a user's email using a token.
    """
    await service.verify_email(data.token)
    return {"message": "Email verified successfully"}


@auth_router.post("/forgot-password")
async def forgot_password(
    data: ForgotPasswordRequest,
    service: AuthServiceDependency,
):
    """
    Initiates the password reset process by sending a reset email.
    """
    # Note: Returning `token_debug` is for development only.
    token = await service.forgot_password(data.email)
    return {"message": "Password reset email sent", "token_debug": token}


@auth_router.post("/reset-password")
async def reset_password(
    data: ResetPasswordRequest,
    service: AuthServiceDependency,
):
    """
    Resets the user's password using the token received via email.
    """
    await service.reset_password(data.token, data.new_password)
    return {"message": "Password updated successfully"}


@auth_router.post("/login")
async def login(
    data: LoginRequest, 
    service: AuthServiceDependency,
    response: Response
):
    """
    Authenticates a user and returns access and refresh tokens.
    """
    access_token, refresh_token = await service.login(data.email, data.password)
    
    # 1. Call the function to set the cookies
    await service._save_tokens_to_session(
        user_email=data.email,
        tokens={"access_token": access_token, "refresh_token": refresh_token},
        response=response
    )
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }

@auth_router.post("/refresh-token")
async def refresh_token(
    refresh_token: str,
    service: AuthServiceDependency,
):
    """
    Refreshes the access token using a valid refresh token.
    """
    new_access_token, new_refresh_token = await service.refresh_access_token(refresh_token)
    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
    }

@auth_router.post("/logout")
async def logout(
    service: AuthServiceDependency,
    # Inject the Response object to clear cookies
    response: Response,
    # Inject the refresh token from the cookie
    refresh_token: str = Cookie(None, alias="refresh_token"), 
):
    """
    Logs out the user by revoking the refresh token and clearing cookies.
    """
    if refresh_token:
        await service.logout(refresh_token)
        await service._clear_tokens_from_session(response)

    return {"message": "Logged out successfully"}