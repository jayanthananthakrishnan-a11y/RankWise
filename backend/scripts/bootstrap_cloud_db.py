"""One-command idempotent cloud database bootstrap for Rankwise (Supabase PostgreSQL).

Zero external LLM API keys required. Executes:
    1. Enables pg_trgm (and optional vector) extensions on PostgreSQL, creates tables,
       and creates GIN/trigram search indexes.
    2. Seeds the 29 curated Indian products (seed_products.py) with search_tags.
    3. Imports verified Indian products from Open Food Facts API v2 (import_openfoodfacts.py).
    4. Ingests FSSAI / ICMR-NIN / WHO scientific insight chunks (ingest_rag_docs.py).
    5. Prints a complete verification summary.

Usage (PowerShell, from backend/):
    $env:DATABASE_URL="postgresql://postgres.<ref>:<pass>@aws-0-<region>.pooler.supabase.com:6543/postgres"
    .\\.venv\\Scripts\\python.exe -m scripts.bootstrap_cloud_db
"""

import argparse
import asyncio
import logging
import os
from pathlib import Path
import sys
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings, get_settings
from app.database import build_async_engine, check_db_health, init_db
from app.models.product import Product
from app.models.rag import ScientificChunk
from scripts.import_openfoodfacts import run_import
from scripts.ingest_rag_docs import ingest_scientific_chunks
from scripts.seed_products import seed_indian_products


async def bootstrap_database(
    *,
    database_url: str | None = None,
    skip_off: bool = False,
    off_target_per_category: int = 70,
    off_max_total: int = 520,
    off_client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Execute full idempotent cloud/local database bootstrap and return summary."""
    if database_url:
        os.environ["DATABASE_URL"] = database_url

    get_settings.cache_clear()
    settings: Settings = get_settings()

    engine = build_async_engine(settings)
    session_factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )

    try:
        # 1. Enable pg_trgm, create tables & search indexes
        await init_db(engine)

        async with session_factory() as session:
            # 2. Seed 29 curated Indian products
            seed_stats = await seed_indian_products(session)

            # 3. Import Open Food Facts India catalog
            off_stats: dict[str, Any] = {"skipped": True}
            if not skip_off:
                off_stats = await run_import(
                    session,
                    target_per_category=off_target_per_category,
                    max_total=off_max_total,
                    client=off_client,
                )

            # 4. Ingest FSSAI / ICMR-NIN / WHO scientific insight chunks
            rag_stats = await ingest_scientific_chunks(session)

            # 5. Collect verification metrics
            db_health = await check_db_health(session)
            total_products = int(
                (await session.scalar(select(func.count()).select_from(Product))) or 0
            )
            cat_rows = (
                await session.execute(
                    select(Product.category, func.count())
                    .group_by(Product.category)
                    .order_by(Product.category)
                )
            ).all()
            products_by_category = {cat: int(cnt) for cat, cnt in cat_rows}

            total_chunks = int(
                (await session.scalar(select(func.count()).select_from(ScientificChunk)))
                or 0
            )

        return {
            "db_health": db_health,
            "seed_stats": seed_stats,
            "off_stats": off_stats,
            "rag_stats": rag_stats,
            "verification": {
                "total_products": total_products,
                "products_by_category": products_by_category,
                "total_scientific_chunks": total_chunks,
            },
        }
    finally:
        await engine.dispose()


def _print_summary(summary: dict[str, Any]) -> None:
    health = summary["db_health"]
    ver = summary["verification"]
    print("\n" + "=" * 64)
    print("RANKWISE CLOUD BOOTSTRAP SUMMARY")
    print("=" * 64)
    print(f"Database Dialect   : {health['dialect']}")
    print(f"pg_trgm Enabled    : {health.get('pg_trgm_enabled')}")
    print(f"Curated Seed       : {summary['seed_stats']}")
    print(f"Open Food Facts    : {summary['off_stats']}")
    print(f"Scientific Chunks  : {summary['rag_stats']}")
    print(f"Total Products     : {ver['total_products']}")
    for cat, cnt in ver["products_by_category"].items():
        print(f"  - {cat}: {cnt}")
    print(f"Insight Chunks     : {ver['total_scientific_chunks']}")
    print("=" * 64 + "\n")


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bootstrap Rankwise database schema, Indian catalog, and scientific insights."
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="Target PostgreSQL/SQLite URL (defaults to DATABASE_URL env var).",
    )
    parser.add_argument(
        "--skip-off",
        action="store_true",
        help="Skip Open Food Facts API import (useful for quick schema/seed tests).",
    )
    parser.add_argument("--off-target-per-category", type=int, default=70)
    parser.add_argument("--off-max-total", type=int, default=520)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    summary = await bootstrap_database(
        database_url=args.database_url,
        skip_off=args.skip_off,
        off_target_per_category=args.off_target_per_category,
        off_max_total=args.off_max_total,
    )
    _print_summary(summary)


if __name__ == "__main__":
    asyncio.run(main())
