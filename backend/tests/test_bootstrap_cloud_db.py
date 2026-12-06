"""Integration test for scripts/bootstrap_cloud_db.py (zero LLM keys required)."""

from pathlib import Path

import httpx

from scripts.bootstrap_cloud_db import bootstrap_database


async def test_bootstrap_cloud_db_end_to_end_and_idempotent(tmp_path: Path) -> None:
    db_file = tmp_path / "cloud_bootstrap.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"

    mock_off_products = [
        {
            "code": "8909999000011",
            "product_name": "Mocked Cloud Rolled Oats",
            "brands": "CloudOats",
            "categories_tags": ["en:breakfast-cereals", "en:oatmeal"],
            "quantity": "500 g",
            "ingredients_text_en": "100% Wholegrain Rolled Oats",
            "nutriments": {
                "energy-kcal_100g": 375,
                "carbohydrates_100g": 62,
                "sugars_100g": 1.2,
                "proteins_100g": 13,
                "fiber_100g": 10,
                "fat_100g": 7.5,
                "saturated-fat_100g": 1.3,
                "sodium_100g": 0.01,
            },
        }
    ]

    def off_handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("categories_tags_en") == "breakfast-cereals" and request.url.params.get("page") == "1":
            return httpx.Response(200, json={"products": mock_off_products})
        return httpx.Response(200, json={"products": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(off_handler)) as mock_client:
        summary1 = await bootstrap_database(
            database_url=db_url,
            off_target_per_category=10,
            off_max_total=50,
            off_client=mock_client,
        )

        assert summary1["db_health"]["database"] == "connected"
        assert summary1["seed_stats"]["inserted"] == 29
        assert summary1["off_stats"]["inserted"] == 1
        assert summary1["verification"]["total_products"] == 30
        assert summary1["verification"]["total_scientific_chunks"] == 12

        # Re-run to verify full idempotency
        summary2 = await bootstrap_database(
            database_url=db_url,
            off_target_per_category=10,
            off_max_total=50,
            off_client=mock_client,
        )
        assert summary2["seed_stats"]["inserted"] == 0
        assert summary2["off_stats"]["inserted"] == 0
        assert summary2["verification"]["total_products"] == 30
