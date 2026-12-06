"""Deterministic side-by-side product comparison with FSSAI/ICMR-NIN/WHO insight cards."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.products import build_product_detail
from app.database import get_db
from app.models.product import Product
from app.schemas.intelligence import (
    CompareRequest,
    CompareResponse,
    NutrientComparisonRow,
    ShelfCompareRequest,
    ShelfCompareResponse,
    ShelfRankedItem,
)
from app.schemas.product import ProductSummaryResponse, ScientificInsightSchema
from app.services.insights_service import match_scientific_insights
from app.services.search_engine import resolve_shelf_items

router = APIRouter(tags=["compare"])

_NUTRIENT_COMPARISON_SPEC: tuple[tuple[str, str, str, str], ...] = (
    ("calories_kcal", "Calories", "kcal", "lower_is_better"),
    ("total_carbs_g", "Total Carbohydrates", "g", "neutral"),
    ("total_sugars_g", "Total Sugars", "g", "lower_is_better"),
    ("added_sugars_g", "Added Sugars", "g", "lower_is_better"),
    ("protein_g", "Protein", "g", "higher_is_better"),
    ("fibre_g", "Dietary Fibre", "g", "higher_is_better"),
    ("total_fat_g", "Total Fat", "g", "lower_is_better"),
    ("saturated_fat_g", "Saturated Fat", "g", "lower_is_better"),
    ("trans_fat_g", "Trans Fat", "g", "lower_is_better"),
    ("sodium_mg", "Sodium", "mg", "lower_is_better"),
)


def _build_nutrition_matrix(products: list[Product]) -> list[NutrientComparisonRow]:
    """Build deterministic side-by-side nutrient rows preserving None (NULL != 0)."""
    rows: list[NutrientComparisonRow] = []
    for key, label, unit, direction in _NUTRIENT_COMPARISON_SPEC:
        values: dict[str, float | None] = {}
        known: list[tuple[str, float]] = []
        for prod in products:
            val: float | None = getattr(prod, key)
            pid_str = str(prod.id)
            values[pid_str] = val
            if val is not None:
                known.append((pid_str, float(val)))

        best_ids: list[str] = []
        if known and direction != "neutral":
            target_val = (
                min(v for _, v in known)
                if direction == "lower_is_better"
                else max(v for _, v in known)
            )
            best_ids = [pid for pid, v in known if v == target_val]

        rows.append(
            NutrientComparisonRow(
                nutrient_key=key,
                label=label,
                unit=unit,
                direction=direction,
                values_by_product=values,
                best_product_ids=best_ids,
            )
        )
    return rows


def _build_comparison_explanation(
    products: list[Product],
    winner: Product | None,
    cross_category_warning: str | None,
) -> str:
    """Generate a transparent, deterministic comparison summary from verified facts."""
    ranked = sorted(
        products,
        key=lambda p: (p.rankwise_score is not None, p.rankwise_score or -1.0),
        reverse=True,
    )
    parts: list[str] = []
    if winner is not None and winner.rankwise_score is not None:
        runner_up = ranked[1] if len(ranked) > 1 else None
        if runner_up is not None and runner_up.rankwise_score is not None:
            gap = round(winner.rankwise_score - runner_up.rankwise_score, 1)
            parts.append(
                f"{winner.name} ({winner.rankwise_score}/100) ranks ahead of "
                f"{runner_up.name} ({runner_up.rankwise_score}/100) by {gap} points."
            )
        else:
            parts.append(
                f"{winner.name} leads this comparison with a Rankwise Score of {winner.rankwise_score}/100."
            )

        winner_strengths = (winner.score_breakdown or {}).get("strengths") or []
        if winner_strengths:
            parts.append("Why it leads: " + " ".join(winner_strengths[:2]))

        if runner_up is not None:
            runner_weaknesses = (runner_up.score_breakdown or {}).get("weaknesses") or []
            if runner_weaknesses:
                parts.append(
                    f"Trade-offs in {runner_up.name}: " + " ".join(runner_weaknesses[:2])
                )
    else:
        parts.append(
            "One or more compared products lack sufficient declared nutrients for a full Rankwise Score comparison."
        )

    if cross_category_warning:
        parts.append(cross_category_warning)

    return " ".join(parts)


@router.post("/compare", response_model=CompareResponse)
async def compare_products(
    payload: CompareRequest,
    db: AsyncSession = Depends(get_db),
) -> CompareResponse:
    """Compare 2-4 products deterministically per 100g/100ml with scientific insight cards."""
    if len(set(payload.product_ids)) != len(payload.product_ids):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Duplicate product_ids are not allowed in a comparison.",
        )

    rows = list(
        (
            await db.scalars(
                select(Product).where(Product.id.in_(payload.product_ids))
            )
        ).all()
    )
    by_id = {p.id: p for p in rows}
    missing = [str(pid) for pid in payload.product_ids if pid not in by_id]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Products not found: {', '.join(missing)}",
        )

    products = [by_id[pid] for pid in payload.product_ids]
    detailed_products = [
        await build_product_detail(
            db, p, include_alternatives=False, include_insights=False
        )
        for p in products
    ]

    categories = {p.category for p in products}
    units = {p.nutrition_unit_basis for p in products}
    warnings: list[str] = []
    if len(categories) > 1:
        warnings.append(
            "Note: Compared products belong to different categories; Rankwise Scores are category-relative."
        )
    if len(units) > 1:
        warnings.append(
            "Note: Compared products mix per-100g (solid) and per-100ml (liquid) nutrition bases."
        )
    cross_category_warning = " ".join(warnings) if warnings else None

    scoreable = [p for p in products if p.rankwise_score is not None]
    winner: Product | None = (
        max(scoreable, key=lambda p: float(p.rankwise_score or 0.0))
        if scoreable
        else None
    )

    matrix = _build_nutrition_matrix(products)
    explanation = _build_comparison_explanation(products, winner, cross_category_warning)
    insights = await match_scientific_insights(db, products)

    return CompareResponse(
        products=detailed_products,
        winner_product_id=winner.id if winner else None,
        winner_name=winner.name if winner else None,
        cross_category_warning=cross_category_warning,
        nutrition_matrix=matrix,
        explanation=explanation,
        scientific_insights=[
            ScientificInsightSchema(
                topic_tag=ins.topic_tag,
                title=ins.title,
                summary=ins.summary,
                source_org=ins.source_org,
                document_title=ins.document_title,
                source_url=ins.source_url,
            )
            for ins in insights
        ],
    )


@router.post("/shelf-compare", response_model=ShelfCompareResponse)
async def shelf_compare_products(
    payload: ShelfCompareRequest,
    db: AsyncSession = Depends(get_db),
) -> ShelfCompareResponse:
    """Resolve and rank 2-6 physical shop-shelf packets from highest to lowest Rankwise Score."""
    raw_items = [
        {"query": item.query, "product_id": item.product_id}
        for item in payload.items
    ]
    resolved = await resolve_shelf_items(db, raw_items, market=payload.market)

    matched = [r for r in resolved if r.product is not None]
    unmatched = [r for r in resolved if r.product is None]

    # Sort matched items deterministically from highest to lowest Rankwise Score
    matched.sort(
        key=lambda r: (
            r.product is not None and r.product.rankwise_score is not None,
            float(r.product.rankwise_score) if (r.product and r.product.rankwise_score is not None) else -1.0,
            r.confidence,
        ),
        reverse=True,
    )

    ranked_items: list[ShelfRankedItem] = []
    for idx, res in enumerate(matched, start=1):
        ranked_items.append(
            ShelfRankedItem(
                input_query=res.input_query,
                match_type=res.match_type,
                matched_note=res.matched_note,
                shelf_rank=idx,
                product=ProductSummaryResponse.model_validate(res.product),
            )
        )
    for res in unmatched:
        ranked_items.append(
            ShelfRankedItem(
                input_query=res.input_query,
                match_type=res.match_type,
                matched_note=res.matched_note,
                shelf_rank=None,
                product=None,
            )
        )

    best_pick = ranked_items[0] if matched else None
    matched_products = [r.product for r in matched if r.product is not None]
    insights = await match_scientific_insights(db, matched_products) if matched_products else []

    sibling_count = sum(1 for r in matched if r.match_type == "closest_sibling")
    if best_pick and best_pick.product:
        summary = (
            f"Best option on this shelf: {best_pick.product.brand} — {best_pick.product.name} "
            f"(Rankwise Score: {best_pick.product.rankwise_score}/100)."
        )
        if sibling_count:
            summary += f" ({sibling_count} item(s) matched via closest available sibling.)"
        if unmatched:
            summary += f" ({len(unmatched)} item(s) could not be matched safely.)"
    else:
        summary = "None of the entered shelf items could be safely matched to our verified catalog."

    return ShelfCompareResponse(
        market=payload.market.upper(),
        best_shelf_pick=best_pick,
        ranked_items=ranked_items,
        summary=summary,
        scientific_insights=[
            ScientificInsightSchema(
                topic_tag=ins.topic_tag,
                title=ins.title,
                summary=ins.summary,
                source_org=ins.source_org,
                document_title=ins.document_title,
                source_url=ins.source_url,
            )
            for ins in insights
        ],
    )
