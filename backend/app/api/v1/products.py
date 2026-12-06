"""Product browsing, deterministic scoring preview, ingestion, and category endpoints."""

from datetime import datetime, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.product import Product
from app.schemas.product import (
    CategoryMetadataResponse,
    CategoryRuleSchema,
    HabitUpgradeLadderSchema,
    NormalizedNutritionSchema,
    ProductCreateRequest,
    ProductDetailResponse,
    ProductListResponse,
    ProductSummaryResponse,
    ScientificInsightSchema,
    ScoreBreakdownSchema,
    ScorePreviewRequest,
    ScorePreviewResponse,
)
from app.services.insights_service import (
    get_habit_upgrade_ladder,
    match_scientific_insights,
)
from app.services.normalizer import (
    RawNutritionInput,
    extract_search_tags,
    normalize_nutrition,
)
from app.services.scoring_engine import (
    CATEGORY_PROFILES,
    SCORING_VERSION,
    calculate_rankwise_score,
    resolve_category,
)
from app.services.search_engine import fuzzy_search_products

router = APIRouter(tags=["products & scoring"])


@router.get("/categories", response_model=list[CategoryMetadataResponse])
async def list_categories(
    market: str = Query(default="IN", max_length=16),
    db: AsyncSession = Depends(get_db),
) -> list[CategoryMetadataResponse]:
    """Return supported food categories, counts, and scoring methodologies."""
    counts_stmt = (
        select(Product.category, func.count(Product.id))
        .where(Product.market == market)
        .group_by(Product.category)
    )
    counts_result = await db.execute(counts_stmt)
    counts_map = {str(cat): int(cnt) for cat, cnt in counts_result.all()}

    return [
        CategoryMetadataResponse(
            category=profile.category,
            display_name=profile.display_name,
            unit_basis=profile.unit_basis,
            scoring_version=SCORING_VERSION,
            description=profile.description,
            product_count=counts_map.get(profile.category, 0),
            nutrient_rules=[
                CategoryRuleSchema(
                    field_name=rule.field_name,
                    display_label=rule.display_label,
                    direction=rule.direction,
                    weight=rule.weight,
                    best_value=rule.best_value,
                    worst_value=rule.worst_value,
                    unit=rule.unit,
                )
                for rule in profile.nutrient_rules
            ],
        )
        for profile in CATEGORY_PROFILES.values()
    ]


@router.post("/products/score-preview", response_model=ScorePreviewResponse)
async def preview_product_score(payload: ScorePreviewRequest) -> ScorePreviewResponse:
    """Deterministically normalize nutrition (per-100g/ml) and compute Rankwise Score."""
    try:
        raw_input = RawNutritionInput(
            basis=payload.nutrition.basis,
            serving_size_g_ml=payload.nutrition.serving_size_g_ml,
            is_liquid=payload.nutrition.is_liquid,
            calories_kcal=payload.nutrition.calories_kcal,
            energy_kj=payload.nutrition.energy_kj,
            total_carbs_g=payload.nutrition.total_carbs_g,
            total_sugars_g=payload.nutrition.total_sugars_g,
            added_sugars_g=payload.nutrition.added_sugars_g,
            protein_g=payload.nutrition.protein_g,
            fibre_g=payload.nutrition.fibre_g,
            total_fat_g=payload.nutrition.total_fat_g,
            saturated_fat_g=payload.nutrition.saturated_fat_g,
            trans_fat_g=payload.nutrition.trans_fat_g,
            sodium_mg=payload.nutrition.sodium_mg,
            sodium_g=payload.nutrition.sodium_g,
            salt_g=payload.nutrition.salt_g,
            ingredients_raw=payload.ingredients_raw,
        )
        normalized = normalize_nutrition(raw_input)
        score = calculate_rankwise_score(
            normalized,
            category=payload.category,
            ingredient_flags=payload.ingredient_flags,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return ScorePreviewResponse(
        normalized_nutrition=NormalizedNutritionSchema(
            nutrition_unit_basis=normalized.nutrition_unit_basis,
            serving_size_g_ml=normalized.serving_size_g_ml,
            calories_kcal=normalized.calories_kcal,
            total_carbs_g=normalized.total_carbs_g,
            total_sugars_g=normalized.total_sugars_g,
            added_sugars_g=normalized.added_sugars_g,
            protein_g=normalized.protein_g,
            fibre_g=normalized.fibre_g,
            total_fat_g=normalized.total_fat_g,
            saturated_fat_g=normalized.saturated_fat_g,
            trans_fat_g=normalized.trans_fat_g,
            sodium_mg=normalized.sodium_mg,
        ),
        completeness_score=normalized.completeness_score,
        missing_nutrients=normalized.missing_nutrients,
        conversion_notes=normalized.conversion_notes,
        score=ScoreBreakdownSchema(**score.to_breakdown_dict()),
    )


@router.post(
    "/products",
    response_model=ProductDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(
    payload: ProductCreateRequest,
    db: AsyncSession = Depends(get_db),
) -> ProductDetailResponse:
    """Ingest a product, normalize nutrition, compute Rankwise Score, and persist."""
    try:
        canonical_category = resolve_category(payload.category)
        raw_input = RawNutritionInput(
            basis=payload.nutrition.basis,
            serving_size_g_ml=payload.nutrition.serving_size_g_ml,
            is_liquid=payload.nutrition.is_liquid,
            calories_kcal=payload.nutrition.calories_kcal,
            energy_kj=payload.nutrition.energy_kj,
            total_carbs_g=payload.nutrition.total_carbs_g,
            total_sugars_g=payload.nutrition.total_sugars_g,
            added_sugars_g=payload.nutrition.added_sugars_g,
            protein_g=payload.nutrition.protein_g,
            fibre_g=payload.nutrition.fibre_g,
            total_fat_g=payload.nutrition.total_fat_g,
            saturated_fat_g=payload.nutrition.saturated_fat_g,
            trans_fat_g=payload.nutrition.trans_fat_g,
            sodium_mg=payload.nutrition.sodium_mg,
            sodium_g=payload.nutrition.sodium_g,
            salt_g=payload.nutrition.salt_g,
            ingredients_raw=payload.ingredients_raw,
        )
        normalized = normalize_nutrition(raw_input)
        score = calculate_rankwise_score(
            normalized,
            category=canonical_category,
            ingredient_flags=payload.ingredient_flags,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    product = Product(
        name=payload.name.strip(),
        brand=payload.brand.strip(),
        category=canonical_category,
        subcategory=payload.subcategory,
        market=payload.market.upper(),
        barcode=payload.barcode,
        description=payload.description,
        image_url=payload.image_url,
        package_size_g_ml=payload.package_size_g_ml,
        serving_size_g_ml=normalized.serving_size_g_ml,
        nutrition_unit_basis=normalized.nutrition_unit_basis,
        calories_kcal=normalized.calories_kcal,
        total_carbs_g=normalized.total_carbs_g,
        total_sugars_g=normalized.total_sugars_g,
        added_sugars_g=normalized.added_sugars_g,
        protein_g=normalized.protein_g,
        fibre_g=normalized.fibre_g,
        total_fat_g=normalized.total_fat_g,
        saturated_fat_g=normalized.saturated_fat_g,
        trans_fat_g=normalized.trans_fat_g,
        sodium_mg=normalized.sodium_mg,
        ingredients_raw=payload.ingredients_raw,
        oils_and_fats=payload.oils_and_fats,
        additives=payload.additives,
        allergens=payload.allergens,
        ingredient_flags=payload.ingredient_flags,
        search_tags=extract_search_tags(
            name=payload.name.strip(),
            brand=payload.brand.strip(),
            category=canonical_category,
            subcategory=payload.subcategory,
            description=payload.description,
            ingredients_raw=payload.ingredients_raw,
            ingredient_flags=payload.ingredient_flags,
            calories_kcal=normalized.calories_kcal,
            total_sugars_g=normalized.total_sugars_g,
            added_sugars_g=normalized.added_sugars_g,
            protein_g=normalized.protein_g,
            fibre_g=normalized.fibre_g,
            sodium_mg=normalized.sodium_mg,
        ),
        data_source=payload.data_source,
        field_sources=payload.field_sources,
        last_verified_at=datetime.now(timezone.utc),
        completeness_score=normalized.completeness_score,
        verification_status=payload.verification_status,
        rankwise_score=score.rankwise_score,
        scoring_version=score.scoring_version,
        score_breakdown=score.to_breakdown_dict(),
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)

    return await build_product_detail(db, product)


@router.get("/products", response_model=ProductListResponse)
async def list_products(
    category: str | None = Query(default=None),
    market: str | None = Query(default=None),
    q: str | None = Query(default=None, min_length=1, max_length=120),
    sort_by: Literal["score_desc", "score_asc", "name_asc"] = Query(
        default="score_desc"
    ),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> ProductListResponse:
    """Browse and filter food products sorted by deterministic Rankwise Score."""
    canonical_cat: str | None = None
    if category:
        try:
            canonical_cat = resolve_category(category)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    if q:
        total, rows = await fuzzy_search_products(
            db,
            query=q,
            category=canonical_cat,
            market=market,
            sort_by=sort_by,
            limit=limit,
            offset=offset,
        )
        return ProductListResponse(
            total=total,
            limit=limit,
            offset=offset,
            items=[ProductSummaryResponse.model_validate(row) for row in rows],
        )

    stmt = select(Product)
    count_stmt = select(func.count()).select_from(Product)

    if canonical_cat:
        stmt = stmt.where(Product.category == canonical_cat)
        count_stmt = count_stmt.where(Product.category == canonical_cat)

    if market:
        market_code = market.strip().upper()
        stmt = stmt.where(Product.market == market_code)
        count_stmt = count_stmt.where(Product.market == market_code)

    if sort_by == "score_desc":
        stmt = stmt.order_by(
            Product.rankwise_score.desc().nulls_last(), Product.name.asc()
        )
    elif sort_by == "score_asc":
        stmt = stmt.order_by(
            Product.rankwise_score.asc().nulls_last(), Product.name.asc()
        )
    else:
        stmt = stmt.order_by(Product.name.asc())

    total = int((await db.scalar(count_stmt)) or 0)
    rows = (await db.scalars(stmt.offset(offset).limit(limit))).all()

    return ProductListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[ProductSummaryResponse.model_validate(row) for row in rows],
    )


@router.get("/products/{product_id}", response_model=ProductDetailResponse)
async def get_product_detail(
    product_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ProductDetailResponse:
    """Fetch complete product details, standardized nutrition, and category rank."""
    product = await db.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' not found.",
        )
    return await build_product_detail(db, product)


async def build_product_detail(
    db: AsyncSession,
    product: Product,
    *,
    include_alternatives: bool = True,
    include_insights: bool = True,
) -> ProductDetailResponse:
    """Compute category rank and similar healthier alternatives deterministically."""
    category_total = int(
        (
            await db.scalar(
                select(func.count())
                .select_from(Product)
                .where(
                    Product.category == product.category,
                    Product.market == product.market,
                )
            )
        )
        or 0
    )

    category_rank: int | None = None
    if product.rankwise_score is not None:
        higher_count = int(
            (
                await db.scalar(
                    select(func.count())
                    .select_from(Product)
                    .where(
                        Product.category == product.category,
                        Product.market == product.market,
                        Product.rankwise_score.is_not(None),
                        Product.rankwise_score > product.rankwise_score,
                    )
                )
            )
            or 0
        )
        category_rank = higher_count + 1

    alternatives: list[ProductSummaryResponse] = []
    if include_alternatives:
        alt_stmt = select(Product).where(
            Product.category == product.category,
            Product.market == product.market,
            Product.id != product.id,
            Product.rankwise_score.is_not(None),
        )
        if product.rankwise_score is not None:
            better_stmt = (
                alt_stmt.where(Product.rankwise_score > product.rankwise_score)
                .order_by(Product.rankwise_score.desc(), Product.name.asc())
                .limit(3)
            )
            alt_rows = list((await db.scalars(better_stmt)).all())
            if not alt_rows:
                # Already top-ranked in category: show closest peer alternatives
                peer_stmt = (
                    alt_stmt.order_by(Product.rankwise_score.desc(), Product.name.asc())
                    .limit(3)
                )
                alt_rows = list((await db.scalars(peer_stmt)).all())
        else:
            alt_rows = list(
                (
                    await db.scalars(
                        alt_stmt.order_by(Product.rankwise_score.desc(), Product.name.asc()).limit(3)
                    )
                ).all()
            )
        alternatives = [ProductSummaryResponse.model_validate(row) for row in alt_rows]

    insights = (
        await match_scientific_insights(db, [product]) if include_insights else []
    )
    ladder = get_habit_upgrade_ladder(product.category) if include_insights else None

    base = ProductDetailResponse.model_validate(product)
    base.category_rank = category_rank
    base.category_total = category_total
    base.similar_alternatives = alternatives
    base.scientific_insights = [
        ScientificInsightSchema(
            topic_tag=ins.topic_tag,
            title=ins.title,
            summary=ins.summary,
            source_org=ins.source_org,
            document_title=ins.document_title,
            source_url=ins.source_url,
        )
        for ins in insights
    ]
    if ladder is not None:
        base.habit_ladder = HabitUpgradeLadderSchema(
            category=ladder.category,
            headline=ladder.headline,
            starting_point=ladder.starting_point,
            better_packaged_swap=ladder.better_packaged_swap,
            whole_food_upgrade=ladder.whole_food_upgrade,
            practical_tip=ladder.practical_tip,
        )
    return base
