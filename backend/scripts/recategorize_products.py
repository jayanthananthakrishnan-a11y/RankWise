"""Idempotent category cleanup, rescoring, and search_tags refresh script.

Fixes miscategorized Open Food Facts products (e.g., noodles, fruit drinks,
cookies, cereals, syrups, or condensed milk tagged under Confectioneries),
recomputes category-relative Rankwise Scores, and refreshes `search_tags`
across all products.

Usage (from backend/):
    python -m scripts.recategorize_products --dry-run
    python -m scripts.recategorize_products
"""

import argparse
import asyncio
import logging
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import async_session_factory, init_db
from app.services.catalog_maintenance import recategorize_and_refresh


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Re-categorize miscategorized products, rescore moved items, and refresh search_tags."
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    await init_db()
    async with async_session_factory() as session:
        summary = await recategorize_and_refresh(session, dry_run=args.dry_run)
    print(
        f"Scanned={summary['total_scanned']} Reassigned={summary['reassigned_count']} "
        f"TagsUpdated={summary['tags_updated']} DryRun={summary['dry_run']}"
    )
    for item in summary["reassigned"]:
        print(f"  MOVED: {item['brand']} — {item['name']} | {item['from']} -> {item['to']}")


if __name__ == "__main__":
    asyncio.run(main())
