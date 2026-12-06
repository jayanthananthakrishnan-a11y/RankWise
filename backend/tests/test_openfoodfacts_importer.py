"""Unit and integration tests for Open Food Facts India importer (fully mocked HTTP)."""

from collections.abc import AsyncGenerator
import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
from app.models.product import Product
from scripts.import_openfoodfacts import (
    map_off_category,
    parse_off_product,
    parse_quantity_g_ml,
    run_import,
)
from scripts.seed_products import seed_indian_products


def test_map_off_category_priority_and_quantity_parsing() -> None:
    assert map_off_category(["en:snacks", "en:biscuits-and-cakes", "en:biscuits"])[0] == "biscuits_and_cookies"  # type: ignore[index]
    assert map_off_category(["en:snacks", "en:chocolates", "en:dark-chocolates"])[0] == "chocolate_and_confectionery"  # type: ignore[index]
    assert map_off_category(["en:breakfasts", "en:breakfast-cereals", "en:mueslis"])[0] == "breakfast_cereals_and_bars"  # type: ignore[index]
    assert map_off_category(["en:spreads", "en:peanut-butters"])[0] == "dairy_and_spreads"  # type: ignore[index]
    assert map_off_category(["en:noodles", "en:instant-noodles"])[0] == "instant_and_ready_to_eat"  # type: ignore[index]
    assert map_off_category(["en:unrelated-tag"]) is None

    assert parse_quantity_g_ml("200 g") == 200.0
    assert parse_quantity_g_ml("1.5 L") == 1500.0
    assert parse_quantity_g_ml("0.5 kg") == 500.0
    assert parse_quantity_g_ml("pack") is None


def test_parse_off_product_quality_gate_and_null_preservation() -> None:
    valid_raw = {
        "code": "8901234567890",
        "product_name": "Rolled Oats Muesli",
        "brands": "Sample Brand, Parent Co",
        "categories_tags": ["en:breakfast-cereals", "en:mueslis"],
        "quantity": "400 g",
        "serving_quantity": "40",
        "image_front_url": "https://images.openfoodfacts.org/example.jpg",
        "ingredients_text_en": "Rolled Oats (55%), Whole Wheat, Almonds, Honey",
        "additives_tags": ["en:e322"],
        "allergens_tags": ["en:nuts"],
        "nutriments": {
            "energy-kcal_100g": 390,
            "carbohydrates_100g": 65,
            "sugars_100g": 12,
            # added-sugars_100g intentionally omitted -> MUST remain None!
            "proteins_100g": 11,
            "fiber_100g": 9,
            "fat_100g": 8,
            "saturated-fat_100g": 1.5,
            "sodium_100g": 0.05,  # 50 mg
        },
    }
    parsed = parse_off_product(valid_raw)
    assert parsed is not None
    assert parsed["category"] == "breakfast_cereals_and_bars"
    assert parsed["brand"] == "Sample Brand"
    assert parsed["added_sugars_g"] is None
    assert parsed["trans_fat_g"] is None
    assert parsed["sodium_mg"] == pytest.approx(50.0)
    assert parsed["package_size_g_ml"] == 400.0
    assert parsed["data_source"] == "openfoodfacts"
    assert parsed["rankwise_score"] is not None

    # Junk: missing energy or <3 macros must be rejected
    incomplete_raw = {
        "code": "111",
        "product_name": "Incomplete Snack",
        "brands": "Brand",
        "categories_tags": ["en:snacks"],
        "nutriments": {"energy-kcal_100g": 450, "fat_100g": 20},
    }
    assert parse_off_product(incomplete_raw) is None

    # Corrupted physical contradiction: sugars > 100g
    corrupt_raw = {
        "code": "222",
        "product_name": "Corrupt Item",
        "brands": "Brand",
        "categories_tags": ["en:snacks"],
        "nutriments": {
            "energy-kcal_100g": 400,
            "carbohydrates_100g": 50,
            "sugars_100g": 150,
            "proteins_100g": 5,
            "fat_100g": 10,
        },
    }
    assert parse_off_product(corrupt_raw) is None


async def test_off_import_idempotency_and_curated_protection(tmp_path: Path) -> None:
    db_file = tmp_path / "off_test.db"
    eng = create_async_engine(
        f"sqlite+aiosqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_maker = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False)

    # Seed curated products first (includes barcode 8901063093102 Britannia NutriChoice Digestive)
    async with session_maker() as session:
        await seed_indian_products(session, use_llm=False)

    mock_products = [
        # Collides with curated barcode -> MUST NOT overwrite curated_seed
        {
            "code": "8901063093102",
            "product_name": "OFF Overwrite Attempt Digestive",
            "brands": "Britannia",
            "categories_tags": ["en:biscuits"],
            "nutriments": {
                "energy-kcal_100g": 480,
                "carbohydrates_100g": 65,
                "sugars_100g": 16,
                "proteins_100g": 8,
                "fat_100g": 19,
                "saturated-fat_100g": 8.5,
                "sodium_100g": 0.4,
            },
        },
        # Fresh valid OFF peanut butter product
        {
            "code": "8906000000001",
            "product_name": "Pintola Unsweetened Peanut Butter",
            "brands": "Pintola",
            "categories_tags": ["en:spreads", "en:peanut-butters"],
            "quantity": "350 g",
            "ingredients_text_en": "100% Roasted Peanuts",
            "nutriments": {
                "energy-kcal_100g": 620,
                "carbohydrates_100g": 18,
                "sugars_100g": 4,
                "added-sugars_100g": 0,
                "proteins_100g": 30,
                "fiber_100g": 9,
                "fat_100g": 49,
                "saturated-fat_100g": 7,
                "sodium_100g": 0.01,
            },
        },
    ]

    def off_handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("categories_tags_en") == "spreads" and request.url.params.get("page") == "1":
            return httpx.Response(200, json={"products": mock_products})
        return httpx.Response(200, json={"products": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(off_handler)) as mock_client:
        async with session_maker() as session:
            summary1 = await run_import(
                session, target_per_category=10, max_total=50, client=mock_client
            )
            assert summary1["inserted"] == 1
            assert summary1["skipped_curated"] == 1

            # Second run updates the OFF item without inserting duplicates
            summary2 = await run_import(
                session, target_per_category=10, max_total=50, client=mock_client
            )
            assert summary2["inserted"] == 0
            assert summary2["updated"] == 1
            assert summary2["skipped_curated"] == 1

            curated = await session.scalar(
                select(Product).where(Product.barcode == "8901063093102")
            )
            assert curated is not None
            assert curated.data_source == "curated_seed"
            assert curated.name == "Britannia NutriChoice Digestive"

    await eng.dispose()
