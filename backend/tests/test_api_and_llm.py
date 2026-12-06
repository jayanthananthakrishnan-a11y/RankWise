"""Integration tests for core FastAPI product, category, and health endpoints."""

from collections.abc import AsyncGenerator
from pathlib import Path

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import app


@pytest.fixture
async def test_client(tmp_path: Path) -> AsyncGenerator[httpx.AsyncClient, None]:
    db_file = tmp_path / "test_rankwise.db"
    test_engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_maker = async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False
    )

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()
    await test_engine.dispose()


async def test_health_and_categories_endpoints(test_client: httpx.AsyncClient) -> None:
    health_resp = await test_client.get("/health")
    assert health_resp.status_code == 200
    body = health_resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["dialect"] == "sqlite"
    assert body["engine_mode"] == "deterministic"

    cat_resp = await test_client.get("/api/v1/categories")
    assert cat_resp.status_code == 200
    cats = cat_resp.json()
    assert len(cats) == 8
    slugs = {c["category"] for c in cats}
    assert slugs == {
        "chocolate_and_confectionery",
        "biscuits_and_cookies",
        "chips_and_savoury",
        "ice_cream_and_frozen_desserts",
        "packaged_beverages",
        "breakfast_cereals_and_bars",
        "dairy_and_spreads",
        "instant_and_ready_to_eat",
    }

    # Ensure retired /assistant endpoint is no longer mounted
    asst_resp = await test_client.post(
        "/api/v1/assistant", json={"question": "hello"}
    )
    assert asst_resp.status_code == 404


async def test_score_preview_and_product_crud(test_client: httpx.AsyncClient) -> None:
    preview_payload = {
        "category": "chips",
        "nutrition": {
            "basis": "per_serving",
            "serving_size_g_ml": 25.0,
            "calories_kcal": 125.0,
            "total_carbs_g": 14.0,
            "total_sugars_g": 0.5,
            "added_sugars_g": None,
            "protein_g": 2.0,
            "fibre_g": 1.5,
            "total_fat_g": 6.0,
            "saturated_fat_g": 1.0,
            "trans_fat_g": 0.0,
            "sodium_mg": 140.0,
        },
        "ingredients_raw": "Potatoes, Sunflower Oil, Salt",
        "ingredient_flags": {"cooking_method": "baked", "oil_type": "sunflower"},
    }
    preview_resp = await test_client.post(
        "/api/v1/products/score-preview", json=preview_payload
    )
    assert preview_resp.status_code == 200
    preview = preview_resp.json()
    assert preview["normalized_nutrition"]["calories_kcal"] == 500.0
    assert preview["normalized_nutrition"]["added_sugars_g"] is None
    assert preview["normalized_nutrition"]["trans_fat_g"] == 0.0
    assert "added_sugars_g" in preview["missing_nutrients"]
    assert preview["score"]["is_scoreable"] is True

    create_payload = {
        "name": "Test Baked Sea Salt Chips",
        "brand": "Rankwise Test",
        "market": "IN",
        **preview_payload,
    }
    create_resp = await test_client.post("/api/v1/products", json=create_payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["category"] == "chips_and_savoury"
    assert created["category_rank"] == 1
    assert created["category_total"] == 1
    assert created["added_sugars_g"] is None
    assert "baked" in (created["search_tags"] or [])
    assert len(created["scientific_insights"]) >= 1

    list_resp = await test_client.get("/api/v1/products?category=chips&market=IN")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    detail_resp = await test_client.get(f"/api/v1/products/{created['id']}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["id"] == created["id"]
