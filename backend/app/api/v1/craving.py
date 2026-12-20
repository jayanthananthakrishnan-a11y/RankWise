"""Deterministic e-commerce craving and sensory keyword search endpoint."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.intelligence import (
    CravingMatchItem,
    CravingRequest,
    CravingResponse,
    InterpretedIntentSchema,
)
from app.schemas.product import HabitUpgradeLadderSchema, ProductSummaryResponse
from app.services.insights_service import get_habit_upgrade_ladder
from app.services.scoring_engine import resolve_category
from app.services.search_engine import search_by_craving

router = APIRouter(tags=["craving"])


@router.post("/craving", response_model=CravingResponse)
async def craving_search(
    payload: CravingRequest,
    db: AsyncSession = Depends(get_db),
) -> CravingResponse:
    """Interpret craving keywords/typos deterministically and rank Indian products."""
    canonical_cat: str | None = None
    if payload.category:
        try:
            canonical_cat = resolve_category(payload.category)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    res = await search_by_craving(
        db,
        payload.query,
        market=payload.market,
        category=canonical_cat,
        sort_by=payload.sort_by,
        limit=payload.limit,
        offset=payload.offset,
    )
    intent = res.intent
    matches = res.matches

    ladder_cat = (
        canonical_cat
        if canonical_cat
        else (
            matches[0].product.category
            if matches
            else (intent.categories[0] if intent.categories else None)
        )
    )
    ladder = get_habit_upgrade_ladder(ladder_cat)

    return CravingResponse(
        query=payload.query,
        market=payload.market.upper(),
        sort_by=payload.sort_by,
        limit=payload.limit,
        offset=payload.offset,
        interpreted_intent=InterpretedIntentSchema(
            categories=list(intent.categories),
            keywords=intent.keywords,
            target_tags=intent.target_tags,
            texture_tags=intent.texture_tags,
            flavour_tags=intent.flavour_tags,
            nutritional_focus=intent.nutritional_focus,
            fuzzy_corrections=intent.fuzzy_corrections,
            intent_summary=intent.intent_summary,
        ),
        total_matches=res.total_matches,
        category_counts=res.category_counts,
        results=[
            CravingMatchItem(
                product=ProductSummaryResponse.model_validate(m.product),
                relevance_score=m.relevance_score,
                combined_score=m.combined_score,
                match_reasons=m.match_reasons,
            )
            for m in matches
        ],
        habit_ladder=(
            HabitUpgradeLadderSchema(
                category=ladder.category,
                headline=ladder.headline,
                starting_point=ladder.starting_point,
                better_packaged_swap=ladder.better_packaged_swap,
                whole_food_upgrade=ladder.whole_food_upgrade,
                practical_tip=ladder.practical_tip,
            )
            if ladder is not None
            else None
        ),
    )
