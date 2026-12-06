"""SQLAlchemy ORM model for versioned category scoring profiles & audit logs."""

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.types import PortableJSONB


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ScoringProfile(Base):
    """Stores versioned category-specific scoring rules for transparency and auditability."""

    __tablename__ = "scoring_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    scoring_version: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    weights_config: Mapped[dict[str, Any]] = mapped_column(
        PortableJSONB(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
