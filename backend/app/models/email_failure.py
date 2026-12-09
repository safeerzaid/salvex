"""
Emails that could not be delivered (sign-up codes, resent codes, password resets, ...). The user is
never told, so that responses do not reveal whether an address is registered; this table lets an
administrator see the failures instead. Only administrators can read it (it holds full addresses).
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class EmailFailure(Base):
    __tablename__ = "email_failures"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(40), nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(254), nullable=False)
    error_class: Mapped[str] = mapped_column(String(100), nullable=False)
    error_message: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
