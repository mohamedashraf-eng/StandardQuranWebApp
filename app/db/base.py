# app/db/base.py

# Import the Base from the new file
from app.db.base_class import Base  # noqa: F401

# Import all your models here (so Alembic sees them)
from app.models.user import User  # noqa: F401
from app.models.refresh_token import RefreshToken  # noqa: F401
from app.models.email_token import EmailToken  # noqa: F401
from app.models.oauth_account import OAuthAccount  # noqa: F401

