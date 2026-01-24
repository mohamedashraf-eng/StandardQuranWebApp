import secrets
from datetime import datetime, timedelta
from jose import jwt
from passlib.context import CryptContext
import hmac
import hashlib

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def static_hash(value: str) -> str:
    # Use your secret key as the 'key' for the HMAC
    key = settings.STATIC_SALT.encode() 
    msg = value.encode()
    
    # This will ALWAYS return the same result for the same 'value'
    return hmac.new(key, msg, hashlib.sha256).hexdigest()
    
def hash_value(value: str) -> str:
    return pwd_context.hash(value)


def verify_value(value: str, hashed: str) -> bool:
    return pwd_context.verify(value, hashed)


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload = {"sub": subject, "exp": expire}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def generate_email_token() -> str:
    """
    Generates a cryptographically secure random token.
    Used for email verification and password reset.
    """
    return secrets.token_urlsafe(48)
