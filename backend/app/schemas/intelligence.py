"""Pydantic request and response contracts for deterministic /compare and /craving."""

from typing import Any, Literal
import uuid

from pydantic import BaseModel, Field, model_validator

from app.schemas.product import (
    HabitUpgradeLadderSchema,
    ProductDetailResponse,
    ProductSummaryResponse,
    ScientificInsightSchema,
)


# -----------------------------------------------------------------------------
# /api/v1/compare
# -----------------------------------------------------------------------------
class CompareRequest(BaseModel):
    """Compare 2 to 4 products side by side."""

    product_ids: list[uuid.UUID] = Field(..., min_length=2, max_length=4)


class NutrientComparisonRow(BaseModel):
    """Side-by-side comparison of one standardized nutrient across products."""

    nutrient_key: str
    label: str
    unit: str
    direction: str  # "lower_is_better" | "higher_is_better" | "neutral"
    values_by_product: dict[str, float | None]
    best_product_ids: list[str] = Field(default_factory=list)


class CompareResponse(BaseModel):
    """Deterministic side-by-side comparison + scientific insight cards."""

    products: list[ProductDetailResponse]
    winner_product_id: uuid.UUID | None = None
    winner_name: str | None = None
    cross_category_warning: str | None = None
    nutrition_matrix: list[NutrientComparisonRow]
    explanation: str
    scientific_insights: list[ScientificInsightSchema] = Field(default_factory=list)
    disclaimer: str = (
        "Rankwise provides comparative nutritional decision support based on FSSAI, "
        "ICMR-NIN, and WHO guidelines, not medical or clinical dietary advice."
    )


# -----------------------------------------------------------------------------
# /api/v1/craving
# -----------------------------------------------------------------------------
class CravingRequest(BaseModel):
    """Smart e-commerce craving & sensory keyword search request."""

    query: str = Field(..., min_length=2, max_length=300)
    market: str = Field(default="IN", min_length=2, max_length=16)
    category: str | None = Field(default=None, max_length=64)
    sort_by: Literal["score_desc", "score_asc", "name_asc", "relevance"] = Field(
        default="score_desc"
    )
    limit: int | None = Field(default=None, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)


class InterpretedIntentSchema(BaseModel):
    """Deterministic interpretation of the user's craving query."""

    categories: list[str]
    keywords: list[str]
    target_tags: list[str]
    texture_tags: list[str]
    flavour_tags: list[str]
    nutritional_focus: list[str]
    fuzzy_corrections: dict[str, str] = Field(default_factory=dict)
    intent_summary: str


class CravingMatchItem(BaseModel):
    """Single ranked craving result."""

    product: ProductSummaryResponse
    relevance_score: float
    combined_score: float
    match_reasons: list[str]


class CravingResponse(BaseModel):
    """Deterministic e-commerce craving search response."""

    query: str
    market: str
    sort_by: str = "score_desc"
    limit: int | None = None
    offset: int = 0
    interpreted_intent: InterpretedIntentSchema
    total_matches: int
    category_counts: dict[str, int] = Field(default_factory=dict)
    results: list[CravingMatchItem]
    habit_ladder: HabitUpgradeLadderSchema | None = None


# -----------------------------------------------------------------------------
# /api/v1/shelf-compare
# -----------------------------------------------------------------------------
class ShelfItemInput(BaseModel):
    """A single physical shelf item specified by query string or product_id."""

    query: str | None = Field(default=None, max_length=200)
    product_id: uuid.UUID | None = None

    @model_validator(mode="before")
    @classmethod
    def coerce_string(cls, value: Any) -> Any:
        if isinstance(value, str):
            return {"query": value}
        return value


class ShelfCompareRequest(BaseModel):
    """Compare 2 to 6 items physically sitting on a shop shelf."""

    items: list[ShelfItemInput] = Field(..., min_length=2, max_length=6)
    market: str = Field(default="IN", min_length=2, max_length=16)


class ShelfRankedItem(BaseModel):
    """One resolved and ranked shelf item."""

    input_query: str
    match_type: str  # "exact" | "closest_sibling" | "unmatched"
    matched_note: str | None = None
    shelf_rank: int | None = None
    product: ProductSummaryResponse | None = None


class ShelfCompareResponse(BaseModel):
    """Ranked shop-shelf comparison with transparent sibling disclosure."""

    market: str
    best_shelf_pick: ShelfRankedItem | None = None
    ranked_items: list[ShelfRankedItem]
    summary: str
    scientific_insights: list[ScientificInsightSchema] = Field(default_factory=list)
    disclaimer: str = (
        "Rankwise provides comparative nutritional decision support based on FSSAI, "
        "ICMR-NIN, and WHO guidelines, not medical advice. Always cross-check the "
        "physical wrapper for latest ingredients and allergens."
    )
