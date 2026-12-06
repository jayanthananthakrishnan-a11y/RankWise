"""SQLAlchemy ORM models for users, preferences, and daily AI rate-limit quotas."""

import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.types import PortableJSONB


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """User account & dietary preference profile."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    external_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True, unique=True, index=True
    )
    email: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True, index=True
    )
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    preferred_market: Mapped[str] = mapped_column(
        String(16), nullable=False, default="IN"
    )
    dietary_preferences: Mapped[dict[str, Any] | None] = mapped_column(
        PortableJSONB(), nullable=True
    )
    allergens: Mapped[list[str] | None] = mapped_column(
        PortableJSONB(), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    daily_quotas: Mapped[list["UserDailyQuota"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserDailyQuota(Base):
    """Tracks per-user live AI call count per UTC day to enforce free-tier quotas."""

    __tablename__ = "user_daily_quotas"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    usage_date: Mapped[date] = mapped_column(Date, nullable=False)
    ai_calls_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user: Mapped[User] = relationship(back_populates="daily_quotas")

    __table_args__ = (
        UniqueConstraint("user_id", "usage_date", name="uq_user_daily_quota"),
    )
