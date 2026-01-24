from datetime import datetime
from sqlalchemy import ForeignKey, DateTime, String, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import Base


class EmailToken(Base):
    """
    Used for:
    - Email verification
    - Password reset
    """

    __tablename__ = "email_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))

    token_hash: Mapped[str]
    purpose: Mapped[str] = mapped_column(String(50))  # verify_email | reset_password

    expires_at: Mapped[datetime]
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )