import logging
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict

from jose import jwt
from passlib.context import CryptContext
import hmac
import hashlib

# Assuming app.core.config.settings is available
from app.core.config import settings

# --- Setup ---
from app.core.logging import get_logger
logger = get_logger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
logger.debug("Password hashing context (bcrypt) initialized.")


# --- Password/Value Hashing and Verification (Bcrypt) ---

def hash_value(value: str) -> str:
    """
    Hashes a sensitive string (e.g., password) using the configured CryptContext (bcrypt).
    """
    # Note: Do not log the 'value' or the resulting hash for security reasons.
    return pwd_context.hash(value)


def verify_value(value: str, hashed: str) -> bool:
    """
    Verifies a string against a hash using the configured CryptContext.
    """
    # Note: Do not log the 'value' or 'hashed' string for security reasons.
    is_valid = pwd_context.verify(value, hashed)
    logger.debug(f"Value verification {'succeeded' if is_valid else 'failed'}.")
    return is_valid


# --- Deterministic Hashing (HMAC for tokens) ---

def static_hash(value: str) -> str:
    """
    Generates a deterministic (non-reversible) hash using HMAC-SHA256 
    with a static salt from settings. Useful for consistently hashing tokens 
    (like refresh tokens) for database storage.
    """
    try:
        key = settings.STATIC_SALT.encode() 
        msg = value.encode()
        
        # This will ALWAYS return the same result for the same 'value' and 'STATIC_SALT'
        hashed = hmac.new(key, msg, hashlib.sha256).hexdigest()
        logger.debug("Generated static HMAC hash.")
        return hashed
    except AttributeError:
        logger.error("settings.STATIC_SALT is not configured. Cannot generate static hash.")
        raise


# --- JWT Token Generation ---

def _create_jwt_token(subject: str, expires_delta: timedelta) -> str:
    """
    Internal helper function to create a JWT with a given subject and expiration delta.
    """
    expire = datetime.utcnow() + expires_delta
    
    # Standard JWT claims: 'sub' (subject), 'exp' (expiration), 'iat' (issued at)
    payload: Dict[str, Any] = {
        "sub": subject, 
        "exp": expire,
        "iat": datetime.utcnow()
    }
    
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(subject: str) -> str:
    """
    Creates a short-lived Access JWT token.
    """
    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = _create_jwt_token(subject, expires_delta)
    logger.info(
        f"Created access token for subject: {subject}. "
        f"Expires in {settings.ACCESS_TOKEN_EXPIRE_MINUTES} minutes."
    )
    return token

def create_refresh_token(subject: str) -> str:
    """
    Creates a long-lived Refresh JWT token.
    """
    expires_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    token = _create_jwt_token(subject, expires_delta)
    logger.info(
        f"Created refresh token for subject: {subject}. "
        f"Expires in {settings.REFRESH_TOKEN_EXPIRE_DAYS} days."
    )
    return token


# --- Cryptographically Secure Random Token Generation ---

def generate_secure_random_token(length: int = 48) -> str:
    """
    Generates a cryptographically secure random URL-safe string.
    Used for non-JWT tokens like email verification or password reset codes.
    """
    token = secrets.token_urlsafe(length)
    logger.info(f"Generated secure random token of length {length}.")
    return token

# Keep the original name as an alias for compatibility
generate_email_token = generate_secure_random_token