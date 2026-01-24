from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated

from app.core.oauth import oauth
from app.db.session import get_db
from app.repositories.user_repository import UserRepository
from app.repositories.oauth_repository import OAuthRepository
from app.api.v1.auth.oauth_service import OAuthService
from app.core.config import settings

oauth_router = APIRouter()

# --- Dependencies ---

async def get_oauth_service(db: AsyncSession = Depends(get_db)) -> OAuthService:
    """Injects OAuthService with its required repositories."""
    return OAuthService(
        UserRepository(db),
        OAuthRepository(db),
    )

def get_oauth_client(provider: str):
    """Dynamically gets the OAuth client and validates the provider exists."""
    client = oauth.create_client(provider)
    if not client:
        raise HTTPException(status_code=404, detail=f"Provider '{provider}' not supported")
    return client

# --- Routes ---

@oauth_router.get("/{provider}/login")
async def oauth_login(provider: str, request: Request):
    client = get_oauth_client(provider)
    
    # Ensure this matches exactly what is in Google Cloud Console
    redirect_uri = f"{settings.OAUTH_REDIRECT_BASE_URL}/{provider}/callback"
    
    return await client.authorize_redirect(request, redirect_uri)


@oauth_router.get("/{provider}/callback")
async def oauth_callback(
    provider: str,
    request: Request,
    service: Annotated[OAuthService, Depends(get_oauth_service)],
):
    client = get_oauth_client(provider)

    try:
        # 1. Exchange authorization code for access token
        # This also handles CSRF/State validation automatically
        token = await client.authorize_access_token(request)
    except Exception as e:
        # Catches MismatchingStateError, MissingTokenError, etc.
        raise HTTPException(status_code=400, detail=f"OAuth validation failed: {str(e)}")
    
    # 2. Extract User Info (OIDC preferred, then fallback to API call)
    user_info = token.get('userinfo')
    if not user_info:
        user_info = await client.userinfo(token=token)
        
    if not user_info:
        raise HTTPException(status_code=400, detail="Could not retrieve user info from provider")

    # 3. Standardize data extraction
    # 'sub' is standard for OIDC (Google), 'id' is common for others (GitHub)
    provider_account_id = str(user_info.get("sub") or user_info.get("id"))
    email = user_info.get("email")
    full_name = user_info.get("name")

    if not email:
        raise HTTPException(
            status_code=400, 
            detail="Provider did not return an email address. Check your OAuth scopes."
        )

    # 4. Process Login/Registration
    access_token, refresh_token = await service.handle_oauth_login(
        provider=provider,
        provider_account_id=provider_account_id,
        email=email,
        full_name=full_name,
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }