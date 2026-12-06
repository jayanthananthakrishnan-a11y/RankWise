"""Backfill deterministic `search_tags` across all existing products in the database.

Usage (from backend/):
    python -m scripts.enrich_search_tags
"""

import asyncio
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory, init_db
from app.models.product import Product
from app.services.normalizer import extract_search_tags


async def enrich_all_products(session: AsyncSession) -> dict[str, int]:
    """Recompute and persist search_tags for every product in the database."""
    products = list((await session.scalars(select(Product))).all())
    updated = 0
    for prod in products:
        prod.search_tags = extract_search_tags(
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
        updated += 1
    await session.commit()
    return {"enriched": updated}


async def main() -> None:
    await init_db()
    async with async_session_factory() as session:
        stats = await enrich_all_products(session)
    print(f"Enriched search_tags: {stats}")


if __name__ == "__main__":
    asyncio.run(main())
