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

    # 5. "cream" and "ice cream" (strictly scoped + sorted healthiest first)
    resp_ice = await client.post(
        "/api/v1/craving", json={"query": "ice cream", "market": "IN"}
    )
    assert resp_ice.status_code == 200
    ice_data = resp_ice.json()
    assert ice_data["total_matches"] >= 2
    assert all(
        r["product"]["category"] == "ice_cream_and_frozen_desserts"
        for r in ice_data["results"]
    )
    ice_scores = [
        r["product"]["rankwise_score"]
        for r in ice_data["results"]
        if r["product"]["rankwise_score"] is not None
    ]
    assert ice_scores == sorted(ice_scores, reverse=True)

    # 6. Craving sort_by (score_asc, name_asc) & category filter
    resp_asc = await client.post(
        "/api/v1/craving",
        json={"query": "creamy", "market": "IN", "sort_by": "score_asc"},
    )
    assert resp_asc.status_code == 200
    asc_scores = [
        r["product"]["rankwise_score"]
        for r in resp_asc.json()["results"]
        if r["product"]["rankwise_score"] is not None
    ]
    assert asc_scores == sorted(asc_scores)
    assert "ice_cream_and_frozen_desserts" in resp_asc.json()["category_counts"]

    resp_az = await client.post(
        "/api/v1/craving",
        json={
            "query": "creamy",
            "market": "IN",
            "category": "ice_cream_and_frozen_desserts",
            "sort_by": "name_asc",
        },
    )
    assert resp_az.status_code == 200
    az_names = [r["product"]["name"].lower() for r in resp_az.json()["results"]]
    assert az_names == sorted(az_names)

    # 7. Typo-tolerant query "bisket" across BOTH /craving and /products?q=bisket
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


def test_category_override_fixes_noisy_off_tags() -> None:
    from scripts.import_openfoodfacts import map_off_category

    assert map_off_category(["en:confectioneries"], brand="Maaza", name="Fruit drink")[0] == "packaged_beverages"  # type: ignore[index]
    assert map_off_category(["en:confectioneries"], brand="Fassi", name="Maggie")[0] == "instant_and_ready_to_eat"  # type: ignore[index]
    assert map_off_category(["en:chocolate-candies"], brand="Britannia", name="Britannia Good day Chocolate Cookies 400g")[0] == "biscuits_and_cookies"  # type: ignore[index]
    assert map_off_category(["en:chocolates"], brand="Kellogg's", name="Kellogg's Choco fills")[0] == "breakfast_cereals_and_bars"  # type: ignore[index]
    assert map_off_category(["en:biscuits"], brand="Britannia", name="Britannia NutriChoice Oats & Almonds")[0] == "biscuits_and_cookies"  # type: ignore[index]
    assert map_off_category(["en:dairy-desserts"], brand="Milky Mist", name="Greek Yogurt")[0] == "dairy_and_spreads"  # type: ignore[index]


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


async def test_craving_strict_global_sorting_and_pagination(
    seeded_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, _ = seeded_client
    queries = [
        "hot",
        "hot and spicy",
        "cream ice cream",
        "something chocolatey and crunchy",
        "refreshing drink without too much sugar",
    ]
    for q in queries:
        full_desc = (
            await client.post(
                "/api/v1/craving",
                json={"query": q, "market": "IN", "sort_by": "score_desc"},
            )
        ).json()
        scores_desc = [
            r["product"]["rankwise_score"]
            for r in full_desc["results"]
            if r["product"]["rankwise_score"] is not None
        ]
        assert len(scores_desc) >= 2, f"Expected >=2 scored matches for {q!r}"
        assert scores_desc == sorted(scores_desc, reverse=True), f"Unsorted desc for {q!r}: {scores_desc}"

        # Paginated pages 1 & 2 must match the globally sorted full result set
        p1 = (
            await client.post(
                "/api/v1/craving",
                json={"query": q, "market": "IN", "sort_by": "score_desc", "limit": 2, "offset": 0},
            )
        ).json()
        p2 = (
            await client.post(
                "/api/v1/craving",
                json={"query": q, "market": "IN", "sort_by": "score_desc", "limit": 2, "offset": 2},
            )
        ).json()
        combined_ids = [r["product"]["id"] for r in p1["results"] + p2["results"]]
        expected_ids = [r["product"]["id"] for r in full_desc["results"][: len(combined_ids)]]
        assert combined_ids == expected_ids

        # Lowest First (score_asc)
        full_asc = (
            await client.post(
                "/api/v1/craving",
                json={"query": q, "market": "IN", "sort_by": "score_asc"},
            )
        ).json()
        scores_asc = [
            r["product"]["rankwise_score"]
            for r in full_asc["results"]
            if r["product"]["rankwise_score"] is not None
        ]
        assert scores_asc == sorted(scores_asc), f"Unsorted asc for {q!r}: {scores_asc}"

        # Alphabetical (name_asc)
        full_az = (
            await client.post(
                "/api/v1/craving",
                json={"query": q, "market": "IN", "sort_by": "name_asc"},
            )
        ).json()
        names_az = [r["product"]["name"].strip().lower() for r in full_az["results"]]
        assert names_az == sorted(names_az), f"Unsorted A-Z for {q!r}: {names_az}"


async def test_craving_strict_product_type_locking_and_date_override(
    seeded_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    from app.services.catalog_maintenance import infer_category_override

    client, _ = seeded_client

    # 1. "refreshing drink without too much sugar" must strictly stay in packaged_beverages
    drink_resp = await client.post(
        "/api/v1/craving",
        json={
            "query": "refreshing drink without too much sugar",
            "market": "IN",
            "sort_by": "score_desc",
        },
    )
    assert drink_resp.status_code == 200
    drink_data = drink_resp.json()
    assert drink_data["total_matches"] >= 3
    assert set(drink_data["category_counts"].keys()) == {"packaged_beverages"}
    assert all(
        r["product"]["category"] == "packaged_beverages"
        for r in drink_data["results"]
    )
    drink_scores = [
        r["product"]["rankwise_score"]
        for r in drink_data["results"]
        if r["product"]["rankwise_score"] is not None
    ]
    assert drink_scores == sorted(drink_scores, reverse=True)

    # 2. "hot and spicy snacks" must return only matching spicy savoury snacks (no chocolates/sweets)
    spicy_resp = await client.post(
        "/api/v1/craving",
        json={"query": "hot and spicy snacks", "market": "IN", "sort_by": "score_desc"},
    )
    assert spicy_resp.status_code == 200
    spicy_data = spicy_resp.json()
    assert spicy_data["total_matches"] >= 3
    assert set(spicy_data["category_counts"].keys()) == {"chips_and_savoury"}
    assert all(
        r["product"]["category"] == "chips_and_savoury"
        for r in spicy_data["results"]
    )
    spicy_names = [r["product"]["name"] for r in spicy_data["results"]]
    assert not any("Classic Salted" in n for n in spicy_names)

    # 3. Farmley Dates / Date Bites & Chikki must never stay in chips_and_savoury
    assert infer_category_override("Farmley", "Farmley Date Bites")[0] == "breakfast_cereals_and_bars"  # type: ignore[index]
    assert infer_category_override("Farmley", "Seedless Dates")[0] == "breakfast_cereals_and_bars"  # type: ignore[index]
    assert infer_category_override("Karia's", "Rajgira peanut chikki")[0] == "chocolate_and_confectionery"  # type: ignore[index]
    assert infer_category_override("Slurrp Farm", "Wheat, Apple & Date With Milk Cereal")[0] == "breakfast_cereals_and_bars"  # type: ignore[index]


async def test_hot_search_excludes_ice_cream_paprika_and_marsala_fuzzy_false_positives(
    seeded_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    from app.models.product import Product
    from app.services.normalizer import extract_search_tags
    from app.services.search_engine import _is_fuzzy_token_match, _resolve_vocab_typo

    client, session_factory = seeded_client

    # 1. Fuzzy & typo safeguards: "marsala" must NEVER map to "masala"
    assert _is_fuzzy_token_match("masala", "marsala") is False
    assert _resolve_vocab_typo("marsala") is None

    # 2. Ice cream containing "Paprika extract" or "Marsala" must NOT match "hot"
    tags = extract_search_tags(
        name="Jackfruit Ice Cream",
        brand="Mercely's",
        category="ice_cream_and_frozen_desserts",
        ingredients_raw="Milk, Sugar, Jackfruit pulp, Paprika extract, Turmeric extract",
    )
    assert "hot" not in tags
    assert "spicy" not in tags

    async with session_factory() as session:
        session.add_all(
            [
                Product(
                    name="Jackfruit Ice Cream",
                    brand="Mercely's",
                    category="ice_cream_and_frozen_desserts",
                    subcategory="Real Dairy Ice Cream",
                    market="IN",
                    data_source="openfoodfacts",
                    nutrition_unit_basis="100g",
                    calories_kcal=180.0,
                    total_sugars_g=19.0,
                    ingredients_raw="Milk, Sugar, Jackfruit pulp, Paprika extract",
                    rankwise_score=65.0,
                    search_tags=tags,
                ),
                Product(
                    name="Marsala Fig Gelato",
                    brand="Artisan",
                    category="ice_cream_and_frozen_desserts",
                    subcategory="Gelato",
                    market="IN",
                    data_source="openfoodfacts",
                    nutrition_unit_basis="100g",
                    calories_kcal=210.0,
                    total_sugars_g=22.0,
                    ingredients_raw="Milk, Fig, Marsala flavouring",
                    rankwise_score=58.0,
                    search_tags=["cold", "creamy", "sweet"],
                ),
            ]
        )
        await session.commit()

    hot_resp = await client.post(
        "/api/v1/craving", json={"query": "hot", "market": "IN", "sort_by": "score_desc"}
    )
    assert hot_resp.status_code == 200
    hot_data = hot_resp.json()
    assert "ice_cream_and_frozen_desserts" not in hot_data["category_counts"]
    assert all(
        r["product"]["category"] != "ice_cream_and_frozen_desserts"
        for r in hot_data["results"]
    )

    marsala_resp = await client.post(
        "/api/v1/craving", json={"query": "masala", "market": "IN", "sort_by": "score_desc"}
    )
    assert marsala_resp.status_code == 200
    marsala_names = [r["product"]["name"] for r in marsala_resp.json()["results"]]
    assert "Marsala Fig Gelato" not in marsala_names


