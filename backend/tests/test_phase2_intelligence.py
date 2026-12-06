"""Integration tests for deterministic e-commerce search, craving tags, compare & insights."""

from collections.abc import AsyncGenerator
from pathlib import Path

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import app
from scripts.ingest_rag_docs import ingest_scientific_chunks
from scripts.seed_products import CURATED_INDIAN_PRODUCTS, seed_indian_products


@pytest.fixture
async def seeded_client(
    tmp_path: Path,
) -> AsyncGenerator[tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]], None]:
    db_file = tmp_path / "phase2_test.db"
    test_engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_maker = async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False
    )

    async with session_maker() as session:
        seed_stats = await seed_indian_products(session)
        assert seed_stats["inserted"] == len(CURATED_INDIAN_PRODUCTS)
        rag_stats = await ingest_scientific_chunks(session)
        assert rag_stats["inserted"] == rag_stats["total"]

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, session_maker

    app.dependency_overrides.clear()
    await test_engine.dispose()


async def test_seeding_idempotency_tags_and_null_preservation(
    seeded_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, session_maker = seeded_client

    async with session_maker() as session:
        stats2 = await seed_indian_products(session)
        assert stats2["inserted"] == 0
        assert stats2["updated"] == len(CURATED_INDIAN_PRODUCTS)

        rag2 = await ingest_scientific_chunks(session)
        assert rag2["inserted"] == 0

    resp = await client.get("/api/v1/products?market=IN&q=5%20Star")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 1
    five_star_id = items[0]["id"]
    assert items[0]["completeness_score"] < 1.0

    detail = (await client.get(f"/api/v1/products/{five_star_id}")).json()
    assert detail["fibre_g"] is None
    assert detail["added_sugars_g"] is None
    assert detail["market"] == "IN"
    assert "chocolatey" in (detail["search_tags"] or [])
    assert len(detail["similar_alternatives"]) >= 1
    assert len(detail["scientific_insights"]) >= 1
    assert detail["habit_ladder"] is not None
    assert detail["habit_ladder"]["category"] == detail["category"]


async def test_compare_deterministic_and_scientific_insights(
    seeded_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _ = seeded_client

    ice_list = (
        await client.get("/api/v1/products?category=ice_cream_and_frozen_desserts")
    ).json()["items"]
    amul_ice = next(p for p in ice_list if "Amul Real Milk" in p["name"])
    kwality_fd = next(p for p in ice_list if "Kwality Wall's" in p["name"])

    resp = await client.post(
        "/api/v1/compare",
        json={"product_ids": [amul_ice["id"], kwality_fd["id"]]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["winner_product_id"] == amul_ice["id"]
    assert amul_ice["name"] in data["explanation"]
    assert any(r["nutrient_key"] == "added_sugars_g" for r in data["nutrition_matrix"])
    assert any(
        ins["topic_tag"] == "ice_cream_vs_frozen_dessert" and ins["source_org"] == "FSSAI"
        for ins in data["scientific_insights"]
    )


async def test_craving_adjectives_sensory_and_fuzzy_typo_search(
    seeded_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _ = seeded_client

    # 1. "hot" -> spicy/masala snacks like Too Yumm! Chinese Hot & Sweet, Lay's Magic Masala, Kurkure
    resp_hot = await client.post(
        "/api/v1/craving", json={"query": "hot", "market": "IN"}
    )
    assert resp_hot.status_code == 200
    hot_data = resp_hot.json()
    assert hot_data["total_matches"] >= 3
    hot_names = [r["product"]["name"] for r in hot_data["results"]]
    assert any("Hot" in n or "Masala" in n for n in hot_names)

    # 2. "spicy" -> spicy/masala snacks
    resp_spicy = await client.post(
        "/api/v1/craving", json={"query": "spicy", "market": "IN"}
    )
    assert resp_spicy.status_code == 200
    assert resp_spicy.json()["total_matches"] >= 3

    # 3. "creamy" -> ice creams / dairy / creamy options
    resp_creamy = await client.post(
        "/api/v1/craving", json={"query": "creamy", "market": "IN"}
    )
    assert resp_creamy.status_code == 200
    creamy_cats = {r["product"]["category"] for r in resp_creamy.json()["results"]}
    assert "ice_cream_and_frozen_desserts" in creamy_cats

    # 4. "chocolatey and crunchy"
    resp_choc = await client.post(
        "/api/v1/craving",
        json={"query": "something chocolatey and crunchy", "market": "IN"},
    )
    assert resp_choc.status_code == 200
    top_choc_names = [r["product"]["name"] for r in resp_choc.json()["results"][:3]]
    assert any("70% Dark Chocolate with Roasted Almonds" in n for n in top_choc_names)

    # 5. Typo-tolerant query "bisket" across BOTH /craving and /products?q=bisket
    resp_typo_craving = await client.post(
        "/api/v1/craving", json={"query": "bisket", "market": "IN"}
    )
    assert resp_typo_craving.status_code == 200
    assert resp_typo_craving.json()["total_matches"] >= 4
    assert any(
        r["product"]["category"] == "biscuits_and_cookies"
        for r in resp_typo_craving.json()["results"]
    )

    resp_typo_products = await client.get("/api/v1/products?q=bisket&market=IN")
    assert resp_typo_products.status_code == 200
    assert resp_typo_products.json()["total"] >= 4
    assert any(
        item["category"] == "biscuits_and_cookies"
        for item in resp_typo_products.json()["items"]
    )
    assert resp_choc.json()["habit_ladder"] is not None


async def test_shelf_compare_exact_sibling_and_unmatched(
    seeded_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _ = seeded_client

    resp = await client.post(
        "/api/v1/shelf-compare",
        json={
            "items": [
                "Lays Magic Masala",
                "Kurkure",
                "Too Yumm",
                "Doritos Nacho",
                "Laundry Detergent XYZ99",
            ],
            "market": "IN",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    ranked = data["ranked_items"]
    assert len(ranked) == 5

    by_input = {r["input_query"]: r for r in ranked}
    assert by_input["Lays Magic Masala"]["match_type"] == "exact"
    assert by_input["Kurkure"]["match_type"] == "exact"
    assert by_input["Too Yumm"]["match_type"] == "exact"

    # Doritos Nacho is not in curated seed -> closest_sibling tortilla/chips fallback
    assert by_input["Doritos Nacho"]["match_type"] == "closest_sibling"
    assert by_input["Doritos Nacho"]["matched_note"] is not None
    assert by_input["Doritos Nacho"]["product"] is not None

    # Non-food item -> unmatched with shelf_rank=None
    assert by_input["Laundry Detergent XYZ99"]["match_type"] == "unmatched"
    assert by_input["Laundry Detergent XYZ99"]["product"] is None
    assert by_input["Laundry Detergent XYZ99"]["shelf_rank"] is None

    # Matched items must be sorted highest to lowest Rankwise Score
    matched_scores = [
        r["product"]["rankwise_score"]
        for r in ranked
        if r["product"] is not None and r["product"]["rankwise_score"] is not None
    ]
    assert matched_scores == sorted(matched_scores, reverse=True)
    assert data["best_shelf_pick"]["shelf_rank"] == 1
    assert "Too Yumm" in data["best_shelf_pick"]["product"]["name"]
