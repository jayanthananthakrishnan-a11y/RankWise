"""Pydantic contracts for nutrition normalization, deterministic scoring, and products."""

from datetime import datetime
from typing import Any, Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class RawNutritionSchema(BaseModel):
    """Input nutrition label prior to per-100g/100ml standardization."""

    basis: Literal["100g", "100ml", "per_serving"] = "100g"
    serving_size_g_ml: float | None = Field(default=None, gt=0)
    is_liquid: bool = False

    calories_kcal: float | None = Field(default=None, ge=0)
    energy_kj: float | None = Field(default=None, ge=0)
    total_carbs_g: float | None = Field(default=None, ge=0)
    total_sugars_g: float | None = Field(default=None, ge=0)
    added_sugars_g: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    fibre_g: float | None = Field(default=None, ge=0)
    total_fat_g: float | None = Field(default=None, ge=0)
    saturated_fat_g: float | None = Field(default=None, ge=0)
    trans_fat_g: float | None = Field(default=None, ge=0)
    sodium_mg: float | None = Field(default=None, ge=0)
    sodium_g: float | None = Field(default=None, ge=0)
    salt_g: float | None = Field(default=None, ge=0)


class NormalizedNutritionSchema(BaseModel):
    """Standardized per-100g/100ml nutrition (null = unknown, never coerced to 0)."""

    nutrition_unit_basis: Literal["100g", "100ml"]
    serving_size_g_ml: float | None = None

    calories_kcal: float | None = None
    total_carbs_g: float | None = None
    total_sugars_g: float | None = None
    added_sugars_g: float | None = None
    protein_g: float | None = None
    fibre_g: float | None = None
    total_fat_g: float | None = None
    saturated_fat_g: float | None = None
    trans_fat_g: float | None = None
    sodium_mg: float | None = None


class ScoreBreakdownSchema(BaseModel):
    """Transparent deterministic Rankwise Score breakdown."""

    rankwise_score: float | None
    is_scoreable: bool
    category: str
    scoring_version: str
    completeness_score: float
    confidence_tier: Literal["high", "medium", "low"]
    base_nutrient_score: float | None
    ingredient_modifier_total: float
    component_scores: dict[str, dict[str, Any]]
    ingredient_modifiers: list[dict[str, Any]]
    strengths: list[str]
    weaknesses: list[str]
    missing_data_notes: list[str]


class ScorePreviewRequest(BaseModel):
    """Stateless request to normalize and deterministically score a product."""

    category: str
    nutrition: RawNutritionSchema
    ingredients_raw: str | None = None
    ingredient_flags: dict[str, Any] = Field(default_factory=dict)


class ScorePreviewResponse(BaseModel):
    """Result of stateless normalization and deterministic scoring."""

    normalized_nutrition: NormalizedNutritionSchema
    completeness_score: float
    missing_nutrients: list[str]
    conversion_notes: list[str]
    score: ScoreBreakdownSchema


class ProductCreateRequest(BaseModel):
    """Create and persist a verified food product with automatic scoring."""

    name: str = Field(..., min_length=1, max_length=255)
    brand: str = Field(..., min_length=1, max_length=160)
    category: str = Field(..., min_length=1, max_length=80)
    subcategory: str | None = Field(default=None, max_length=120)
    market: str = Field(default="IN", min_length=2, max_length=16)
    barcode: str | None = Field(default=None, max_length=64)
    description: str | None = None
    image_url: str | None = Field(default=None, max_length=512)
    package_size_g_ml: float | None = Field(default=None, gt=0)

    nutrition: RawNutritionSchema
    ingredients_raw: str | None = None
    oils_and_fats: list[str] | None = None
    additives: list[str] | None = None
    allergens: list[str] | None = None
    ingredient_flags: dict[str, Any] | None = None

    data_source: str = Field(default="manual_curated", max_length=160)
    field_sources: dict[str, Any] | None = None
    verification_status: str = Field(default="verified", max_length=32)


class ScientificInsightSchema(BaseModel):
    """Contextual FSSAI / ICMR-NIN / WHO scientific note matched deterministically."""

    topic_tag: str
    title: str
    summary: str
    source_org: str
    document_title: str
    source_url: str | None = None


class HabitUpgradeLadderSchema(BaseModel):
    """Category-aware, non-preachy 3-step Habit Upgrade Ladder."""

    category: str
    headline: str
    starting_point: str
    better_packaged_swap: str
    whole_food_upgrade: str
    practical_tip: str


class ProductSummaryResponse(BaseModel):
    """Compact product card payload for search and category browsing."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    brand: str
    category: str
    subcategory: str | None
    market: str
    image_url: str | None
    nutrition_unit_basis: str
    package_size_g_ml: float | None
    serving_size_g_ml: float | None
    rankwise_score: float | None
    scoring_version: str | None
    completeness_score: float
    verification_status: str


class ProductDetailResponse(ProductSummaryResponse):
    """Full product detail including per-100g/ml nutrition, ingredients, and breakdown."""

    barcode: str | None
    description: str | None
    calories_kcal: float | None
    total_carbs_g: float | None
    total_sugars_g: float | None
    added_sugars_g: float | None
    protein_g: float | None
    fibre_g: float | None
    total_fat_g: float | None
    saturated_fat_g: float | None
    trans_fat_g: float | None
    sodium_mg: float | None

    ingredients_raw: str | None
    oils_and_fats: list[str] | None
    additives: list[str] | None
    allergens: list[str] | None
    ingredient_flags: dict[str, Any] | None
    search_tags: list[str] | None = None

    ai_summary: str | None
    ai_pros_cons: dict[str, Any] | None

    data_source: str
    field_sources: dict[str, Any] | None
    last_verified_at: datetime | None
    score_breakdown: dict[str, Any] | None
    category_rank: int | None = None
    category_total: int | None = None
    similar_alternatives: list[ProductSummaryResponse] = Field(default_factory=list)
    scientific_insights: list[ScientificInsightSchema] = Field(default_factory=list)
    habit_ladder: HabitUpgradeLadderSchema | None = None


class ProductListResponse(BaseModel):
    """Paginated list of products."""

    total: int
    limit: int
    offset: int
    items: list[ProductSummaryResponse]


class CategoryRuleSchema(BaseModel):
    """Public representation of a category nutrient scoring rule."""

    field_name: str
    display_label: str
    direction: Literal["penalty", "reward"]
    weight: float
    best_value: float
    worst_value: float
    unit: str


class CategoryMetadataResponse(BaseModel):
    """Public category definition and transparent scoring methodology."""

    category: str
    display_name: str
    unit_basis: str
    scoring_version: str
    description: str
    product_count: int = 0
    nutrient_rules: list[CategoryRuleSchema]
