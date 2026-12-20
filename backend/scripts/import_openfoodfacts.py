"""Idempotent Open Food Facts (India) importer for Rankwise.

Strictly adheres to Rankwise data-integrity guardrails:
    - Zero synthetic, hardcoded, or fabricated nutritional values.
    - Missing OFF fields remain None (SQL NULL) and are never coerced to 0.0.
    - Enforces a strict quality gate (valid name, brand, category, energy + >=3 core nutrients).
    - Protects curated seed products (data_source != 'openfoodfacts') from overwrite.

Usage (from backend/):
    python -m scripts.import_openfoodfacts --target-per-category 60 --max-total 500
    python -m scripts.import_openfoodfacts --dry-run --target-per-category 20
"""

import argparse
import asyncio
from datetime import datetime, timezone
import logging
import math
from pathlib import Path
import re
import sys
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import async_session_factory, init_db
from app.models.product import Product
from app.services.catalog_maintenance import infer_category_override
from app.services.normalizer import (
    RawNutritionInput,
    extract_search_tags,
    normalize_nutrition,
)
from app.services.scoring_engine import (
    CATEGORY_PROFILES,
    CanonicalCategory,
    calculate_rankwise_score,
)
from scripts.seed_products import build_deterministic_summary

logger = logging.getLogger(__name__)

OFF_SEARCH_URL = "https://world.openfoodfacts.org/api/v2/search"
OFF_USER_AGENT = "Rankwise/1.0 (contact@rankwise.app)"
OFF_FIELDS = ",".join(
    [
        "code",
        "product_name",
        "product_name_en",
        "brands",
        "categories_tags",
        "quantity",
        "serving_size",
        "serving_quantity",
        "image_front_url",
        "image_url",
        "ingredients_text_en",
        "ingredients_text",
        "additives_tags",
        "allergens_tags",
        "nutriments",
    ]
)

# OFF category tags swept in order to achieve broad 8-category Indian catalog coverage
OFF_CATEGORY_TAGS: tuple[str, ...] = (
    "chocolates",
    "confectioneries",
    "biscuits-and-cakes",
    "salty-snacks",
    "nuts",
    "snacks",
    "ice-creams",
    "beverages",
    "fruit-juices",
    "breakfast-cereals",
    "cereal-bars",
    "dairies",
    "spreads",
    "noodles",
    "meals",
    "sauces",
)

# Ordered from most specific to broadest so multi-tagged products land accurately
_TAG_PRIORITY_RULES: tuple[tuple[CanonicalCategory, str, set[str]], ...] = (
    (
        "ice_cream_and_frozen_desserts",
        "Ice Cream & Frozen Desserts",
        {
            "en:ice-creams",
            "en:ice-creams-and-sorbets",
            "en:frozen-desserts",
            "en:dairy-desserts",
            "en:kulfi",
            "en:ice-cream-bars",
            "en:ice-cream-tubs",
        },
    ),
    (
        "chocolate_and_confectionery",
        "Chocolate & Confectionery",
        {
            "en:chocolates",
            "en:dark-chocolates",
            "en:milk-chocolates",
            "en:chocolate-bars",
            "en:chocolate-candies",
        },
    ),
    (
        "biscuits_and_cookies",
        "Biscuits & Cookies",
        {
            "en:biscuits",
            "en:cookies",
            "en:biscuits-and-cakes",
            "en:biscuits-and-crackers",
            "en:dry-biscuits",
            "en:chocolate-biscuits",
            "en:wafers",
            "en:rusks",
        },
    ),
    (
        "packaged_beverages",
        "Packaged Beverages",
        {
            "en:beverages",
            "en:fruit-juices",
            "en:sodas",
            "en:carbonated-drinks",
            "en:coconut-waters",
            "en:energy-drinks",
            "en:sweetened-beverages",
            "en:unsweetened-beverages",
            "en:tea-based-beverages",
            "en:flavored-milks",
        },
    ),
    (
        "breakfast_cereals_and_bars",
        "Breakfast Cereals & Bars",
        {
            "en:breakfast-cereals",
            "en:mueslis",
            "en:oatmeal",
            "en:rolled-oats",
            "en:corn-flakes",
            "en:granola",
            "en:cereal-bars",
            "en:protein-bars",
            "en:energy-bars",
        },
    ),
    (
        "dairy_and_spreads",
        "Dairy & Spreads",
        {
            "en:spreads",
            "en:sweet-spreads",
            "en:nut-butters",
            "en:peanut-butters",
            "en:chocolate-spreads",
            "en:jams",
            "en:yogurts",
            "en:cheeses",
            "en:paneer",
            "en:dairies",
            "en:fermented-milk-products",
            "en:butters",
        },
    ),
    (
        "instant_and_ready_to_eat",
        "Instant & Ready-to-Eat",
        {
            "en:noodles",
            "en:instant-noodles",
            "en:pastas",
            "en:meals",
            "en:ready-meals",
            "en:soups",
            "en:sauces",
            "en:tomato-ketchup",
            "en:ketchup",
            "en:condiments",
        },
    ),
    (
        "chocolate_and_confectionery",
        "Confectionery & Sweets",
        {
            "en:candies",
            "en:confectioneries",
            "en:sugar-confectionery",
        },
    ),
    (
        "chips_and_savoury",
        "Chips & Savoury Snacks",
        {
            "en:chips-and-fries",
            "en:crisps",
            "en:potato-crisps",
            "en:salty-snacks",
            "en:namkeen",
            "en:popcorn",
            "en:nuts",
            "en:roasted-nuts",
            "en:extruded-snacks",
            "en:appetizers",
            "en:crackers",
            "en:snacks",
        },
    ),
)

_QUANTITY_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(kg|g|ml|l)\b", re.IGNORECASE)


def _opt_float(nutriments: dict[str, Any], key: str) -> float | None:
    """Extract an optional finite float from OFF nutriments; return None if absent."""
    val = nutriments.get(key)
    if val is None or val == "":
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num):
        return None
    return num


def parse_quantity_g_ml(raw_quantity: Any) -> float | None:
    """Deterministically parse package weight/volume string like '200 g' or '1.5 L'."""
    if not raw_quantity or not isinstance(raw_quantity, str):
        return None
    match = _QUANTITY_RE.search(raw_quantity)
    if not match:
        return None
    amount = float(match.group(1))
    unit = match.group(2).lower()
    if amount <= 0:
        return None
    if unit in ("kg", "l"):
        return round(amount * 1000.0, 2)
    return round(amount, 2)


def map_off_category(
    categories_tags: list[str] | None,
    *,
    brand: str = "",
    name: str = "",
) -> tuple[CanonicalCategory, str] | None:
    """Map Open Food Facts categories_tags to one of Rankwise's 8 canonical categories."""
    override = infer_category_override(brand, name)
    if override is not None:
        return override

    if not categories_tags:
        return None
    tag_set = {str(t).strip().lower() for t in categories_tags if t}
    for canonical, display_sub, match_tags in _TAG_PRIORITY_RULES:
        if tag_set & match_tags:
            # Pick the most specific matched tag as readable subcategory
            matched = sorted(tag_set & match_tags)[-1]
            sub = matched.replace("en:", "").replace("-", " ").title()
            return canonical, sub or display_sub
    return None


def _extract_oils_and_flags(
    category: CanonicalCategory,
    ingredients_raw: str | None,
    additives: list[str],
    name: str,
) -> tuple[list[str], dict[str, Any]]:
    """Deterministically extract factual oil sources and scoring/craving flags from label text."""
    text = (ingredients_raw or "").lower()
    name_low = name.lower()

    oils_found: list[str] = []
    oil_patterns = (
        ("palmolein", "Palmolein oil"),
        ("palm oil", "Palm oil"),
        ("sunflower oil", "Sunflower oil"),
        ("rice bran oil", "Rice bran oil"),
        ("olive oil", "Olive oil"),
        ("coconut oil", "Coconut oil"),
        ("groundnut oil", "Groundnut oil"),
        ("peanut oil", "Peanut oil"),
        ("soybean oil", "Soybean oil"),
        ("milk fat", "Milk fat"),
        ("cocoa butter", "Cocoa butter"),
    )
    for needle, label in oil_patterns:
        if needle in text and label not in oils_found:
            oils_found.append(label)

    flags: dict[str, Any] = {}
    if "hydrogenated" in text or "vanaspati" in text:
        flags["contains_hydrogenated_fat"] = True
    if "artificial flavour" in text or "artificial color" in text or "artificial colour" in text:
        flags["contains_artificial_colours_or_flavours"] = True

    if any(w in text for w in ("sunflower", "olive", "rice bran")):
        flags["oil_type"] = "sunflower" if "sunflower" in text else ("olive" if "olive" in text else "rice_bran")
    elif "palm" in text:
        flags["oil_type"] = "palm"

    if any(w in text for w in ("whole wheat", "atta", "rolled oats", "oats", "ragi", "millet", "multigrain")):
        flags["contains_whole_grain"] = True
    elif text.startswith("refined wheat") or "refined wheat flour" in text[:120] or "maida" in text[:120]:
        flags["refined_flour_primary"] = True

    if any(w in text for w in ("almond", "cashew", "peanut", "hazelnut", "pistachio", "walnut", "chia", "flax")):
        flags["contains_nuts_or_seeds"] = True

    if category == "ice_cream_and_frozen_desserts":
        if "frozen dessert" in name_low or ("vegetable oil" in text and "milk fat" not in text):
            flags["is_vegetable_fat_frozen_dessert"] = True
        elif "milk" in text or "cream" in text:
            flags["is_dairy_ice_cream"] = True

    if category == "packaged_beverages":
        if any(s in text for s in ("aspartame", "acesulfame", "sucralose", "ins 950", "ins 951", "ins 955")):
            flags["contains_artificial_sweeteners"] = True
        if any(p in text for p in ("preservative", "ins 211", "sodium benzoate", "ins 202")):
            flags["contains_preservatives"] = True
        if ("100%" in text or "coconut water" in name_low) and "sugar" not in text:
            flags["is_100pct_fruit_or_coconut_water"] = True

    if category == "chips_and_savoury":
        if "baked" in name_low:
            flags["cooking_method"] = "baked"
        elif "popped" in name_low:
            flags["cooking_method"] = "popped"
        elif "roasted" in name_low:
            flags["cooking_method"] = "roasted"

    # Craving search tags grounded in product metadata
    textures: list[str] = []
    flavours: list[str] = []
    if category in ("chips_and_savoury", "biscuits_and_cookies"):
        textures.append("crunchy")
    if category == "ice_cream_and_frozen_desserts":
        textures.extend(["creamy", "cold"])
    if category == "packaged_beverages":
        textures.extend(["liquid", "refreshing"])
    if "cocoa" in text or "chocolate" in name_low:
        flavours.append("chocolatey")
    if "salt" in text or category == "chips_and_savoury":
        flavours.append("savoury")
    if "masala" in name_low or "spicy" in name_low or "chilli" in text:
        flavours.append("spicy")
    if textures:
        flags["textures"] = textures
    if flavours:
        flags["flavours"] = flavours

    return oils_found, flags


def parse_off_product(raw: dict[str, Any]) -> dict[str, Any] | None:
    """Validate and transform a raw Open Food Facts record into a normalized Product dict.

    Returns None if the record fails the strict Rankwise quality gate.
    """
    barcode = str(raw.get("code") or "").strip()
    if not barcode:
        return None

    name = str(raw.get("product_name_en") or raw.get("product_name") or "").strip()
    if len(name) < 2:
        return None

    brands_raw = str(raw.get("brands") or "").strip()
    brand = brands_raw.split(",")[0].strip() if brands_raw else ""
    if not brand:
        return None

    cat_mapped = map_off_category(
        raw.get("categories_tags"),
        brand=brand,
        name=name,
    )
    if cat_mapped is None:
        return None
    canonical_category, subcategory = cat_mapped

    nutriments = raw.get("nutriments")
    if not isinstance(nutriments, dict) or not nutriments:
        return None

    calories_kcal = _opt_float(nutriments, "energy-kcal_100g")
    energy_kj = _opt_float(nutriments, "energy-kj_100g")
    if energy_kj is None and calories_kcal is None:
        # OFF stores energy_100g in kJ by convention
        energy_kj = _opt_float(nutriments, "energy_100g")

    total_carbs_g = _opt_float(nutriments, "carbohydrates_100g")
    total_sugars_g = _opt_float(nutriments, "sugars_100g")
    added_sugars_g = _opt_float(nutriments, "added-sugars_100g")
    protein_g = _opt_float(nutriments, "proteins_100g")
    fibre_g = _opt_float(nutriments, "fiber_100g")
    total_fat_g = _opt_float(nutriments, "fat_100g")
    saturated_fat_g = _opt_float(nutriments, "saturated-fat_100g")
    trans_fat_g = _opt_float(nutriments, "trans-fat_100g")
    sodium_g = _opt_float(nutriments, "sodium_100g")
    salt_g = _opt_float(nutriments, "salt_100g") if sodium_g is None else None

    # Require calories + at least 3 core macro/sodium nutrients
    core_macro_present = sum(
        1
        for val in (
            total_carbs_g,
            total_sugars_g,
            added_sugars_g,
            protein_g,
            fibre_g,
            total_fat_g,
            saturated_fat_g,
            sodium_g if sodium_g is not None else salt_g,
        )
        if val is not None
    )
    if (calories_kcal is None and energy_kj is None) or core_macro_present < 3:
        return None

    # Physical upper-bound sanity checks against corrupted community entries
    if calories_kcal is not None and calories_kcal > 950.0:
        return None
    if energy_kj is not None and energy_kj > 3980.0:
        return None
    for gram_val in (
        total_carbs_g,
        total_sugars_g,
        added_sugars_g,
        protein_g,
        fibre_g,
        total_fat_g,
        saturated_fat_g,
        trans_fat_g,
    ):
        if gram_val is not None and gram_val > 100.0:
            return None
    if sodium_g is not None and sodium_g > 40.0:
        return None
    if salt_g is not None and salt_g > 100.0:
        return None

    ingredients_raw = str(
        raw.get("ingredients_text_en") or raw.get("ingredients_text") or ""
    ).strip() or None

    is_liquid = canonical_category == "packaged_beverages"
    serving_qty = _opt_float(nutriments, "serving_quantity")
    if serving_qty is None:
        try:
            sq = raw.get("serving_quantity")
            serving_qty = float(sq) if sq not in (None, "") else None
        except (TypeError, ValueError):
            serving_qty = None
    if serving_qty is not None and serving_qty <= 0:
        serving_qty = None

    try:
        normalized = normalize_nutrition(
            RawNutritionInput(
                basis="100ml" if is_liquid else "100g",
                serving_size_g_ml=serving_qty,
                is_liquid=is_liquid,
                calories_kcal=calories_kcal,
                energy_kj=energy_kj,
                total_carbs_g=total_carbs_g,
                total_sugars_g=total_sugars_g,
                added_sugars_g=added_sugars_g,
                protein_g=protein_g,
                fibre_g=fibre_g,
                total_fat_g=total_fat_g,
                saturated_fat_g=saturated_fat_g,
                trans_fat_g=trans_fat_g,
                sodium_g=sodium_g,
                salt_g=salt_g,
                ingredients_raw=ingredients_raw,
            )
        )
    except ValueError:
        return None

    additives = [
        str(tag).replace("en:", "").upper()
        for tag in (raw.get("additives_tags") or [])
        if tag
    ]
    allergens = [
        str(tag).replace("en:", "").replace("-", " ").title()
        for tag in (raw.get("allergens_tags") or [])
        if tag
    ]
    oils_and_fats, flags = _extract_oils_and_flags(
        canonical_category, ingredients_raw, additives, name
    )

    score_result = calculate_rankwise_score(
        normalized,
        category=canonical_category,
        ingredient_flags=flags,
    )
    if not score_result.is_scoreable or score_result.rankwise_score is None:
        return None

    summary, pros_cons = build_deterministic_summary(name, brand, score_result)
    search_tags = extract_search_tags(
        name=name,
        brand=brand,
        category=canonical_category,
        subcategory=subcategory,
        ingredients_raw=ingredients_raw,
        ingredient_flags=flags,
        calories_kcal=normalized.calories_kcal,
        total_sugars_g=normalized.total_sugars_g,
        added_sugars_g=normalized.added_sugars_g,
        protein_g=normalized.protein_g,
        fibre_g=normalized.fibre_g,
        sodium_mg=normalized.sodium_mg,
    )
    image_url = raw.get("image_front_url") or raw.get("image_url") or None
    package_size = parse_quantity_g_ml(raw.get("quantity"))

    return {
        "name": name[:255],
        "brand": brand[:160],
        "category": canonical_category,
        "subcategory": subcategory[:120] if subcategory else None,
        "market": "IN",
        "barcode": barcode[:64],
        "image_url": str(image_url)[:512] if image_url else None,
        "package_size_g_ml": package_size,
        "serving_size_g_ml": normalized.serving_size_g_ml,
        "nutrition_unit_basis": normalized.nutrition_unit_basis,
        "calories_kcal": normalized.calories_kcal,
        "total_carbs_g": normalized.total_carbs_g,
        "total_sugars_g": normalized.total_sugars_g,
        "added_sugars_g": normalized.added_sugars_g,
        "protein_g": normalized.protein_g,
        "fibre_g": normalized.fibre_g,
        "total_fat_g": normalized.total_fat_g,
        "saturated_fat_g": normalized.saturated_fat_g,
        "trans_fat_g": normalized.trans_fat_g,
        "sodium_mg": normalized.sodium_mg,
        "ingredients_raw": ingredients_raw,
        "oils_and_fats": oils_found_or_none(oils_and_fats),
        "additives": additives or None,
        "allergens": allergens or None,
        "ingredient_flags": flags or None,
        "search_tags": search_tags,
        "ai_summary": summary,
        "ai_pros_cons": pros_cons,
        "data_source": "openfoodfacts",
        "field_sources": {
            "source_url": f"https://world.openfoodfacts.org/product/{barcode}",
            "country_tag": "india",
        },
        "last_verified_at": datetime.now(timezone.utc),
        "completeness_score": normalized.completeness_score,
        "verification_status": "openfoodfacts_community",
        "rankwise_score": score_result.rankwise_score,
        "scoring_version": score_result.scoring_version,
        "score_breakdown": score_result.to_breakdown_dict(),
    }


def oils_found_or_none(oils: list[str]) -> list[str] | None:
    return oils if oils else None


async def fetch_off_page(
    client: httpx.AsyncClient,
    category_tag: str,
    page: int,
    page_size: int = 50,
    max_retries: int = 3,
) -> dict[str, Any]:
    """Fetch one page from Open Food Facts India API v2 with polite backoff."""
    params = {
        "countries_tags_en": "india",
        "categories_tags_en": category_tag,
        "page": page,
        "page_size": page_size,
        "fields": OFF_FIELDS,
    }
    headers = {"User-Agent": OFF_USER_AGENT}

    for attempt in range(max_retries):
        try:
            resp = await client.get(OFF_SEARCH_URL, params=params, headers=headers)
            if resp.status_code in (429, 500, 502, 503, 504):
                wait_s = 1.5 * (2**attempt)
                logger.warning(
                    "OFF API HTTP %s for tag=%s page=%s; retrying in %.1fs",
                    resp.status_code,
                    category_tag,
                    page,
                    wait_s,
                )
                await asyncio.sleep(wait_s)
                continue
            resp.raise_for_status()
            return dict(resp.json())
        except httpx.HTTPError as exc:
            if attempt == max_retries - 1:
                logger.warning("OFF fetch failed for tag=%s page=%s: %s", category_tag, page, exc)
                return {"products": []}
            await asyncio.sleep(1.5 * (2**attempt))

    return {"products": []}


async def collect_off_india_products(
    client: httpx.AsyncClient,
    *,
    target_per_category: int = 65,
    max_total: int = 500,
    max_pages_per_tag: int = 6,
    request_delay_s: float = 0.35,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Sweep Open Food Facts India categories and collect quality-gated records."""
    by_barcode: dict[str, dict[str, Any]] = {}
    cat_counts: dict[str, int] = {cat: 0 for cat in CATEGORY_PROFILES}
    skipped_quality = 0
    fetched_raw = 0

    for tag in OFF_CATEGORY_TAGS:
        if len(by_barcode) >= max_total:
            break

        for page in range(1, max_pages_per_tag + 1):
            if len(by_barcode) >= max_total:
                break

            data = await fetch_off_page(client, tag, page=page, page_size=50)
            products = data.get("products") or []
            if not products:
                break

            fetched_raw += len(products)
            for raw in products:
                parsed = parse_off_product(raw)
                if parsed is None:
                    skipped_quality += 1
                    continue

                barcode = parsed["barcode"]
                cat = parsed["category"]
                if barcode in by_barcode:
                    continue
                if cat_counts.get(cat, 0) >= target_per_category:
                    continue

                by_barcode[barcode] = parsed
                cat_counts[cat] = cat_counts.get(cat, 0) + 1
                if len(by_barcode) >= max_total:
                    break

            if len(products) < 50:
                break
            if request_delay_s > 0:
                await asyncio.sleep(request_delay_s)

    stats = {
        "fetched_raw": fetched_raw,
        "accepted": len(by_barcode),
        "skipped_quality": skipped_quality,
    }
    return list(by_barcode.values()), stats


async def upsert_off_products(
    session: AsyncSession,
    records: list[dict[str, Any]],
) -> dict[str, int]:
    """Idempotently upsert OFF records by barcode, preserving curated seed entries."""
    inserted = 0
    updated = 0
    skipped_curated = 0

    barcodes = [r["barcode"] for r in records]
    existing_by_barcode: dict[str, Product] = {}
    if barcodes:
        # Query in chunks of 250 to remain well within SQLite/Postgres parameter limits
        for idx in range(0, len(barcodes), 250):
            chunk = barcodes[idx : idx + 250]
            rows = (
                await session.scalars(
                    select(Product).where(
                        Product.barcode.in_(chunk),
                        Product.market == "IN",
                    )
                )
            ).all()
            for row in rows:
                if row.barcode:
                    existing_by_barcode[row.barcode] = row

    for rec in records:
        barcode = rec["barcode"]
        existing = existing_by_barcode.get(barcode)
        if existing is not None:
            if existing.data_source != "openfoodfacts":
                skipped_curated += 1
                continue
            for key, val in rec.items():
                setattr(existing, key, val)
            updated += 1
        else:
            session.add(Product(**rec))
            inserted += 1

    await session.commit()
    return {
        "inserted": inserted,
        "updated": updated,
        "skipped_curated": skipped_curated,
    }


async def run_import(
    session: AsyncSession,
    *,
    target_per_category: int = 65,
    max_total: int = 500,
    dry_run: bool = False,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Execute end-to-end Open Food Facts India import."""
    if client is not None:
        records, fetch_stats = await collect_off_india_products(
            client,
            target_per_category=target_per_category,
            max_total=max_total,
        )
    else:
        async with httpx.AsyncClient(timeout=25.0) as new_client:
            records, fetch_stats = await collect_off_india_products(
                new_client,
                target_per_category=target_per_category,
                max_total=max_total,
            )

    per_category: dict[str, int] = {}
    for rec in records:
        per_category[rec["category"]] = per_category.get(rec["category"], 0) + 1

    if dry_run:
        return {
            **fetch_stats,
            "per_category": per_category,
            "dry_run": True,
        }

    db_stats = await upsert_off_products(session, records)
    return {
        **fetch_stats,
        **db_stats,
        "per_category": per_category,
        "dry_run": False,
    }


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import verified Indian packaged food products from Open Food Facts."
    )
    parser.add_argument("--target-per-category", type=int, default=65)
    parser.add_argument("--max-total", type=int, default=500)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    await init_db()
    async with async_session_factory() as session:
        summary = await run_import(
            session,
            target_per_category=args.target_per_category,
            max_total=args.max_total,
            dry_run=args.dry_run,
        )
    print(f"Open Food Facts import summary: {summary}")


if __name__ == "__main__":
    asyncio.run(main())
