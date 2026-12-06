"""SQLAlchemy ORM model for persistent AI response caching."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.types import PortableJSONB


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AIResponseCache(Base):
    """Caches comparison narrations and craving query interpretations by deterministic key."""

    __tablename__ = "ai_response_cache"

    cache_key: Mapped[str] = mapped_column(String(255), primary_key=True)
    cache_type: Mapped[str] = mapped_column(
        String(48), nullable=False, default="generic", index=True
    )
    response_payload: Mapped[dict[str, Any]] = mapped_column(
        PortableJSONB(), nullable=False
    )
    model_used: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
