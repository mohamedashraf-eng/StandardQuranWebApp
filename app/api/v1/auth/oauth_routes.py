from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.oauth import oauth
from app.db.session import get_db
from app.repositories.user_repository import UserRepository
from app.repositories.oauth_repository import OAuthRepository
from app.api.v1.auth.oauth_service import OAuthService
from app.core.config import settings

oauth_router = APIRouter()


@oauth_router.get("/{provider}/login")
async def oauth_login(provider: str, request: Request):
    redirect_uri = f"{settings.OAUTH_REDIRECT_BASE_URL}/{provider}/callback"
    client = oauth.create_client(provider)
    return await client.authorize_redirect(request, redirect_uri)


@oauth_router.get("/{provider}/callback")
async def oauth_callback(
    provider: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    client = oauth.create_client(provider)
    token = await client.authorize_access_token(request)
    user_info = await client.get("userinfo", token=token)

    data = user_info.json()

    provider_account_id = data["sub"]
    email = data.get("email")
    full_name = data.get("name")

    service = OAuthService(
        UserRepository(db),
        OAuthRepository(db),
    )

    access, refresh = await service.handle_oauth_login(
        provider,
        provider_account_id,
        email,
        full_name,
    )

    return {
        "access_token": access,
        "refresh_token": refresh
    }
