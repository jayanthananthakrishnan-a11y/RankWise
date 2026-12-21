"""Deterministic category verification, rescoring, and search_tags maintenance."""

import logging
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product
from app.services.normalizer import (
    RawNutritionInput,
    extract_search_tags,
    normalize_nutrition,
)
from app.services.scoring_engine import CanonicalCategory, ScoreResult, calculate_rankwise_score

logger = logging.getLogger(__name__)

_CATEGORY_TEXT_OVERRIDES: tuple[tuple[CanonicalCategory, str, re.Pattern[str]], ...] = (
    (
        "ice_cream_and_frozen_desserts",
        "Ice Cream & Frozen Desserts",
        re.compile(
            r"\b(?:ice\s*cream|icecream|kulfi|sorbet|gelato|frozen\s+dessert)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "instant_and_ready_to_eat",
        "Instant & Ready-to-Eat",
        re.compile(
            r"\b(?:maggi|maggie|instant\s*noodles?|noodles?|ramen|pasta|macaroni|vermicelli|soup|ketchup|tomato\s*sauce|pichkoo|schezwan\s*(?:chutney|sauce)|chutney|tamarind\s*(?:&|and)?\s*date\s*sauce|biriyani|biryani)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "packaged_beverages",
        "Packaged Beverages",
        re.compile(
            r"\b(?:fruit\s*drink|fruit\s*juice|nectar|milk\s*shake|milkshake|flavou?red\s*milk|coconut\s*water|energy\s*drink|soft\s*drink|cold\s*drink|iced\s*tea|lassi|buttermilk|chaas[a]?|maaza|frooti|tropicana|real\s+activ)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "biscuits_and_cookies",
        "Biscuits & Cookies",
        re.compile(
            r"\b(?:cookies?|biscuits?|rusks?|khari|digestives?|dark\s*fantasy|nutrichoice)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "breakfast_cereals_and_bars",
        "Breakfast Cereals & Bars",
        re.compile(
            r"\b(?:kellogg'?s\s+choco\s*fills?|chocos|corn\s*flakes|muesli|museli|rolled\s*oats|masala\s*oats|oats|oatmeal|granola|protein\s*bar|energy\s*bar|cereal\s*bar|milk\s*cereal|date\s*bites?|dry\s*fruit\s*(?:bites?|bars?)|(?:farmley|happilo|nutraj|lion|kimia|medjool|arabian|seedless|black|iranian|oman[i]?|kalmi)\s+dates?|(?:farmley|happilo|nutraj)\b.*\bdates?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "chips_and_savoury",
        "Chips & Savoury Snacks",
        re.compile(
            r"\b(?:banana\s*chips|potato\s*chips|tortilla\s*chips|nachos|kurkure|namkeen|bhujia|bhujiya|sev\s*murmura|sev\s*mamra|popcorn|makhanas?|taka[\s-]*tak|tedh[ae]\s*medh[ae]|mad\s*angles|chataka\s*pataka|chilli\s*chatka|curlz|crax\s*curls|matka\s*jhatka|special\s*mixture|malasa\s*masti)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "dairy_and_spreads",
        "Dairy & Spreads",
        re.compile(
            r"\b(?:milkmaid|condensed\s*milk|greek\s*yogh?urt|yogh?urt|curd|dahi|shrikhand|fresh\s*cream|amul\s+masti|peanut\s*butter|almond\s*butter|chocolate\s*spread|chocolate\s*syrup|hazelnut\s*spread)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "chocolate_and_confectionery",
        "Chocolate & Confectionery",
        re.compile(
            r"\b(?:dark\s*chocolate|milk\s*chocolate|white\s*chocolate|chocolate\s*bar|crystallized\s+in\s+dark\s+chocolate|peanut\s*chikki|rajgira.*\bchikki|\bchikki)\b",
            re.IGNORECASE,
        ),
    ),
)


def infer_category_override(
    brand: str,
    name: str,
) -> tuple[CanonicalCategory, str] | None:
    """Detect unmistakable product identity from brand + name to override noisy OFF tags."""
    text = f"{brand} {name}".strip()
    if not text:
        return None
    for canonical, display_sub, pattern in _CATEGORY_TEXT_OVERRIDES:
        if pattern.search(text):
            return canonical, display_sub
    return None


def _build_rescore_summary(name: str, brand: str, score_result: ScoreResult) -> tuple[str, dict[str, list[str]]]:
    if score_result.rankwise_score is None:
        summary = (
            f"{brand} {name} lacks sufficient declared label parameters for a full Rankwise Score."
        )
    elif score_result.rankwise_score >= 70:
        summary = (
            f"{brand} {name} scores well ({score_result.rankwise_score}/100) within its category."
        )
    elif score_result.rankwise_score >= 45:
        summary = (
            f"{brand} {name} scores moderately ({score_result.rankwise_score}/100) with trade-offs to review."
        )
    else:
        summary = (
            f"{brand} {name} scores low ({score_result.rankwise_score}/100) due to high sugar, sodium, or saturated fat."
        )
    return summary, {
        "pros": score_result.strengths,
        "cons": score_result.weaknesses,
        "missing_notes": score_result.missing_data_notes,
    }


async def recategorize_and_refresh(
    session: AsyncSession,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Audit products, apply category overrides, rescore moved items, and refresh search_tags."""
    products = list((await session.scalars(select(Product))).all())
    reassigned: list[dict[str, str]] = []
    tags_updated = 0

    for prod in products:
        override = infer_category_override(prod.brand, prod.name)
        if override is not None:
            new_cat, new_sub = override
            if new_cat != prod.category:
                reassigned.append(
                    {
                        "id": str(prod.id),
                        "brand": prod.brand,
                        "name": prod.name,
                        "from": prod.category,
                        "to": new_cat,
                    }
                )
                if not dry_run:
                    prod.category = new_cat
                    prod.subcategory = new_sub

                    is_liquid = new_cat == "packaged_beverages"
                    new_basis = "100ml" if is_liquid else "100g"
                    prod.nutrition_unit_basis = new_basis

                    normalized = normalize_nutrition(
                        RawNutritionInput(
                            basis=new_basis,
                            serving_size_g_ml=prod.serving_size_g_ml,
                            is_liquid=is_liquid,
                            calories_kcal=prod.calories_kcal,
                            total_carbs_g=prod.total_carbs_g,
                            total_sugars_g=prod.total_sugars_g,
                            added_sugars_g=prod.added_sugars_g,
                            protein_g=prod.protein_g,
                            fibre_g=prod.fibre_g,
                            total_fat_g=prod.total_fat_g,
                            saturated_fat_g=prod.saturated_fat_g,
                            trans_fat_g=prod.trans_fat_g,
                            sodium_mg=prod.sodium_mg,
                            ingredients_raw=prod.ingredients_raw,
                        )
                    )
                    score_res = calculate_rankwise_score(
                        normalized,
                        category=new_cat,
                        ingredient_flags=prod.ingredient_flags,
                    )
                    summary, pros_cons = _build_rescore_summary(prod.name, prod.brand, score_res)
                    prod.rankwise_score = score_res.rankwise_score
                    prod.scoring_version = score_res.scoring_version
                    prod.score_breakdown = score_res.to_breakdown_dict()
                    prod.ai_summary = summary
                    prod.ai_pros_cons = pros_cons

        new_tags = extract_search_tags(
            name=prod.name,
            brand=prod.brand,
            category=prod.category,
            subcategory=prod.subcategory,
            description=prod.description,
            ingredients_raw=prod.ingredients_raw,
            ingredient_flags=prod.ingredient_flags,
            calories_kcal=prod.calories_kcal,
            total_sugars_g=prod.total_sugars_g,
            added_sugars_g=prod.added_sugars_g,
            protein_g=prod.protein_g,
            fibre_g=prod.fibre_g,
            sodium_mg=prod.sodium_mg,
        )
        if list(prod.search_tags or []) != new_tags:
            tags_updated += 1
            if not dry_run:
                prod.search_tags = new_tags

    if not dry_run and (reassigned or tags_updated):
        await session.commit()

    return {
        "total_scanned": len(products),
        "reassigned_count": len(reassigned),
        "reassigned": reassigned,
        "tags_updated": tags_updated,
        "dry_run": dry_run,
    }
