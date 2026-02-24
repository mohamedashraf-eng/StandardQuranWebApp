import logging
from contextlib import asynccontextmanager
from typing import Dict, Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
# from fastapi_csrf_protect import CsrfProtect
# from fastapi_csrf_protect.exceptions import CsrfProtectError
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel

# --- Local Imports ---
from app.core.config import settings
from app.api.v1.router import api_router
from app.core.logging import get_logger 
# Assuming this file exists and contains your database initialization
from app.db.init_db import create_database_if_not_exists 

# --- Setup ---
logger = get_logger(__name__)
# Alternatively: logger = logging.getLogger(__name__)


# --- Lifespan Context Manager ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for handling startup and shutdown events.
    """
    # --- Startup Logic ---
    logger.info("Starting up application...")
    
    try:
        # 1. Ensure database exists
        await create_database_if_not_exists()
        logger.info("Database checked and ready.")

        # 2. Ensure Alembic is managing schema (Optional: Uncomment if needed)
        # await check_alembic_version() 

    except Exception as e:
        logger.critical(f"Critical startup failure: Database initialization failed. {e}", exc_info=True)
        # In a production scenario, you might want to exit here
    
    logger.info("Application startup complete.")
    
    yield
    
    # --- Shutdown Logic ---
    logger.info("Shutting down application...")


# --- CSRF Configuration ---

class CsrfSettings(BaseModel):
    """Configuration model for fastapi-csrf-protect."""
    secret_key: str = settings.CSRF_SECRET_KEY # Must be a secure, long secret
    token_in_body: bool = False
    token_in_header: bool = True
    header_name: str = "X-CSRF-Token"
    cookie_key: str = "csrf_token"
    # Set based on environment/deployment (lax for local/OAuth, strict for API-only)
    cookie_samesite: str = "lax" 
    cookie_secure: bool = settings.ENVIRONMENT == "production" # True in production (HTTPS)


# @CsrfProtect.load_config
# def get_csrf_config() -> CsrfSettings:
#     """Loads CSRF configuration settings."""
#     logger.debug("Loading CSRF configuration.")
#     return CsrfSettings()


# --- FastAPI App Initialization ---

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    lifespan=lifespan,
    # Optional: Set a default response for JSON parsing errors if needed
    # json_encoders={datetime: lambda dt: dt.isoformat()}
)

# --- Middleware ---

# 1. Session Middleware (Used for CSRF and potentially other session management)
app.add_middleware(
    SessionMiddleware, 
    secret_key=settings.SESSION_SECRET_KEY, # Must be a secure, long secret
    https_only=settings.ENVIRONMENT == "production", 
    same_site="lax"
)
logger.debug("SessionMiddleware added.")

# 2. ProxyHeadersMiddleware (Uncomment if deployed behind a reverse proxy like Nginx, Traefik, etc.)
# app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*") 

# --- Exception Handlers ---

# @app.exception_handler(CsrfProtectError)
# async def csrf_protect_exception_handler(request: Request, exc: CsrfProtectError) -> JSONResponse:
#     """Handles CSRF validation errors."""
#     # Use request.url and client host for better logging detail
#     logger.warning(
#         f"CSRF protection failed for URL: {request.url} from host: {request.client.host}. Reason: {exc.message}"
#     )
#     return JSONResponse(
#         status_code=status.HTTP_400_BAD_REQUEST,
#         content={"detail": "CSRF token validation failed."},
#     )

# --- Router Inclusion ---

app.include_router(api_router, prefix="/api/v1")
logger.debug("API router (v1) included.")

# --- Root Endpoint ---

@app.get("/")
def root():
    """Simple root endpoint check."""
    logger.debug("Root endpoint accessed.")
    return {"message": f"Welcome to {settings.PROJECT_NAME}"}