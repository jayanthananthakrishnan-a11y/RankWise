"""SQLAlchemy ORM model for food products, standardized nutrition, and scoring metadata."""

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.types import PortableJSONB


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Product(Base):
    """Normalized packaged food product with provenance and cached deterministic score."""

    __tablename__ = "products"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    brand: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    subcategory: Mapped[str | None] = mapped_column(String(120), nullable=True)
    market: Mapped[str] = mapped_column(
        String(16), nullable=False, default="IN", index=True
    )
    barcode: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # Packaging & Serving Metadata
    package_size_g_ml: Mapped[float | None] = mapped_column(Float, nullable=True)
    serving_size_g_ml: Mapped[float | None] = mapped_column(Float, nullable=True)
    nutrition_unit_basis: Mapped[str] = mapped_column(
        String(16), nullable=False, default="100g"
    )  # "100g" or "100ml"

    # Standardized Nutrition per 100g or 100ml (NULL == unknown, NEVER coerced to 0)
    calories_kcal: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_carbs_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_sugars_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    added_sugars_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    protein_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    fibre_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_fat_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    saturated_fat_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    trans_fat_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    sodium_mg: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Raw & Structured Ingredients
    ingredients_raw: Mapped[str | None] = mapped_column(Text, nullable=True)
    oils_and_fats: Mapped[list[str] | None] = mapped_column(
        PortableJSONB(), nullable=True
    )
    additives: Mapped[list[str] | None] = mapped_column(
        PortableJSONB(), nullable=True
    )
    allergens: Mapped[list[str] | None] = mapped_column(
        PortableJSONB(), nullable=True
    )
    ingredient_flags: Mapped[dict[str, Any] | None] = mapped_column(
        PortableJSONB(), nullable=True
    )
    search_tags: Mapped[list[str] | None] = mapped_column(
        PortableJSONB(), nullable=True
    )

    # Pre-computed AI Narration (generated at ingestion, never alters scores)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_pros_cons: Mapped[dict[str, Any] | None] = mapped_column(
        PortableJSONB(), nullable=True
    )

    # Provenance & Data Quality
    data_source: Mapped[str] = mapped_column(
        String(160), nullable=False, default="manual_curated"
    )
    field_sources: Mapped[dict[str, Any] | None] = mapped_column(
        PortableJSONB(), nullable=True
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completeness_score: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="verified"
    )

    # Deterministic Rankwise Score Cache
    rankwise_score: Mapped[float | None] = mapped_column(
        Float, nullable=True, index=True
    )
    scoring_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    score_breakdown: Mapped[dict[str, Any] | None] = mapped_column(
        PortableJSONB(), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    __table_args__ = (
        Index("ix_products_category_market_score", "category", "market", "rankwise_score"),
    )
