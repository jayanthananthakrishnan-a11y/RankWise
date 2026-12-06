"""SQLAlchemy ORM model for scientific RAG chunks stored with pgvector embeddings."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.types import PortableVector


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ScientificChunk(Base):
    """Chunked evidence from WHO, FAO, FSSAI, and peer-reviewed nutrition literature."""

    __tablename__ = "scientific_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    source_org: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    document_title: Mapped[str] = mapped_column(String(320), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    topic_tag: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(
        PortableVector(768), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    __table_args__ = (Index("ix_scientific_chunks_org_topic", "source_org", "topic_tag"),)
