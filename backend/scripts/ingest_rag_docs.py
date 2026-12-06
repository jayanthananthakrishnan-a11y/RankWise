"""Idempotent scientific RAG ingestion script for FSSAI, ICMR-NIN, and WHO guidelines.

Usage (from backend/):
    python -m scripts.ingest_rag_docs
    python -m scripts.ingest_rag_docs --skip-embeddings
"""

import argparse
import asyncio
from pathlib import Path
import sys
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory, init_db
from app.models.rag import ScientificChunk


SCIENTIFIC_CHUNKS_DATA: list[dict[str, Any]] = [
    {
        "source_org": "WHO",
        "document_title": "Guideline: Sugars intake for adults and children",
        "source_url": "https://www.who.int/publications/i/item/9789241549028",
        "topic_tag": "added_sugars",
        "chunk_index": 0,
        "chunk_text": (
            "The World Health Organization (WHO) strongly recommends reducing the intake of free sugars "
            "to less than 10% of total daily energy intake in both adults and children, and issues a "
            "conditional recommendation for a further reduction to below 5% of total energy intake "
            "(roughly 25g or 6 teaspoons per day for a 2,000 kcal diet) for additional dental and "
            "metabolic health benefits. Free sugars include monosaccharides and disaccharides added "
            "to foods by manufacturers as well as sugars naturally present in honey, syrups, and "
            "fruit juice concentrates, whereas intrinsic sugars in intact whole fruits and milk are excluded."
        ),
    },
    {
        "source_org": "ICMR-NIN",
        "document_title": "Dietary Guidelines for Indians (2024) — Sugar and HFSS Foods",
        "source_url": "https://www.nin.res.in/dietaryguidelines/index.html",
        "topic_tag": "added_sugars",
        "chunk_index": 1,
        "chunk_text": (
            "The ICMR-National Institute of Nutrition (ICMR-NIN) Dietary Guidelines for Indians (2024) "
            "recommend limiting added sugars to less than 5% of total energy intake (about 20-25g/day "
            "for adults) and avoiding sugar-sweetened beverages, fruit-flavoured drinks, and ultra-processed "
            "high-fat, high-sugar, high-salt (HFSS) snacks as regular staples. Reading nutrition panels "
            "for added sugar per 100g/100ml helps consumers distinguish naturally occurring milk or fruit "
            "sugars from added sucrose, liquid glucose, and invert syrup."
        ),
    },
    {
        "source_org": "ICMR-NIN",
        "document_title": "Dietary Guidelines for Indians (2024) — Fats, Oils and Palm Oil",
        "source_url": "https://www.nin.res.in/dietaryguidelines/index.html",
        "topic_tag": "oils_and_fats",
        "chunk_index": 0,
        "chunk_text": (
            "ICMR-NIN notes that edible oils differ in saturated (SFA), monounsaturated (MUFA), and "
            "polyunsaturated (PUFA) fatty acid composition. Palm oil and palmolein contain roughly 45-50% "
            "saturated fatty acids (primarily palmitic acid) and ~40% MUFA, meaning they contribute a higher "
            "saturated fat load than sunflower, rice bran, groundnut, or mustard oils—but natural palm oil "
            "is free of industrial trans-fatty acids unless it has been partially hydrogenated. A balanced "
            "diet keeps total saturated fat below 10% of energy and favours unsaturated plant oils."
        ),
    },
    {
        "source_org": "WHO",
        "document_title": "Saturated fatty acid and trans-fatty acid intake for adults and children",
        "source_url": "https://www.who.int/publications/i/item/9789240073630",
        "topic_tag": "saturated_and_trans_fats",
        "chunk_index": 0,
        "chunk_text": (
            "WHO recommends reducing saturated fatty acid intake to less than 10% of total energy intake "
            "and replacing saturated fats with polyunsaturated or monounsaturated fats to lower LDL "
            "cholesterol and cardiovascular risk. For trans-fatty acids, WHO recommends keeping intake "
            "below 1% of total energy and eliminating industrially produced trans fats (partially "
            "hydrogenated vegetable oils), which raise LDL cholesterol while simultaneously lowering HDL."
        ),
    },
    {
        "source_org": "FSSAI",
        "document_title": "Food Safety and Standards (Prohibition and Restrictions on Sales) Regulations — Trans Fat Limit",
        "source_url": "https://www.fssai.gov.in/cms/trans-fat.php",
        "topic_tag": "saturated_and_trans_fats",
        "chunk_index": 1,
        "chunk_text": (
            "Under FSSAI regulations effective January 2022, the Food Safety and Standards Authority of "
            "India capped industrially produced trans-fatty acids in all food products, oils, and fats at "
            "not more than 2% of total fat/oil content. Consumers should still inspect ingredient lists "
            "for terms such as 'partially hydrogenated vegetable oil' or 'vanaspati', and distinguish them "
            "from non-hydrogenated palmolein or cocoa butter."
        ),
    },
    {
        "source_org": "FSSAI",
        "document_title": "Food Safety and Standards (Food Products Standards) — Ice Cream vs. Frozen Dessert",
        "source_url": "https://www.fssai.gov.in/cms/food-safety-and-standards-regulations.php",
        "topic_tag": "ice_cream_vs_frozen_dessert",
        "chunk_index": 0,
        "chunk_text": (
            "Under FSSAI Dairy Products and Analogues standards in India, a product may only be labelled "
            "'Ice Cream' if its fat content is derived strictly from milk fat/cream (typically at least 10% "
            "milk fat for standard ice cream). Products that substitute milk fat with edible vegetable oils "
            "such as palmolein or coconut oil must be legally labelled as 'Frozen Dessert' or 'Frozen Confection', "
            "even when packaged and marketed similarly."
        ),
    },
    {
        "source_org": "FSSAI",
        "document_title": "Food Safety and Standards (Labelling and Display) Regulations, 2020",
        "source_url": "https://www.fssai.gov.in/cms/food-safety-and-standards-regulations.php",
        "topic_tag": "food_labelling",
        "chunk_index": 0,
        "chunk_text": (
            "FSSAI Labelling and Display Regulations (2020) mandate packaged foods in India to declare "
            "energy (kcal), protein, carbohydrates, total sugars, added sugars, total fat, saturated fat, "
            "trans fat, and sodium per 100g or 100ml alongside per-serving %RDA contributions, ingredient "
            "lists in descending order of weight, and explicit allergen declarations. Older or exempt small-pack "
            "labels may omit optional fields like dietary fibre, which should be treated as undeclared rather than zero."
        ),
    },
    {
        "source_org": "WHO",
        "document_title": "Guideline: Sodium intake for adults and children",
        "source_url": "https://www.who.int/publications/i/item/9789241504836",
        "topic_tag": "sodium",
        "chunk_index": 0,
        "chunk_text": (
            "WHO recommends reducing sodium intake to less than 2,000 mg per day (equivalent to less than "
            "5 g of salt per day) in adults to lower blood pressure and reduce the risk of cardiovascular "
            "disease and stroke. In packaged savoury snacks and chips, sodium per 100g can range from "
            "350 mg to over 900 mg, making per-100g comparison essential when choosing lower-sodium options."
        ),
    },
    {
        "source_org": "ICMR-NIN",
        "document_title": "Dietary Guidelines for Indians (2024) — Salt, Sodium and Savoury Snacks",
        "source_url": "https://www.nin.res.in/dietaryguidelines/index.html",
        "topic_tag": "sodium",
        "chunk_index": 1,
        "chunk_text": (
            "ICMR-NIN advises restricting daily salt intake to no more than 5 g/day (2,000 mg sodium) and "
            "highlighting hidden sodium in extruded snacks, namkeen, biscuits, and salted chips. Baking "
            "or popping snacks reduces total fat compared to deep frying, though consumers should still "
            "check sodium levels per 100g because seasoning blends can keep sodium elevated even in baked snacks."
        ),
    },
    {
        "source_org": "WHO",
        "document_title": "Carbohydrate intake for adults and children — Dietary Fibre & Whole Grains",
        "source_url": "https://www.who.int/publications/i/item/9789240073593",
        "topic_tag": "fibre_and_whole_grains",
        "chunk_index": 0,
        "chunk_text": (
            "WHO recommends that adults consume at least 25 g of naturally occurring dietary fibre per day "
            "primarily from whole grains, legumes, fruits, and vegetables. In biscuits and grain-based snacks, "
            "checking whether whole wheat (atta), oats, or millets (such as ragi) appear as the first "
            "ingredient—rather than refined wheat flour (maida)—indicates meaningfully higher fibre and micronutrient retention."
        ),
    },
    {
        "source_org": "WHO",
        "document_title": "Use of non-sugar sweeteners: WHO guideline",
        "source_url": "https://www.who.int/publications/i/item/9789240073616",
        "topic_tag": "sweeteners_and_beverages",
        "chunk_index": 0,
        "chunk_text": (
            "WHO notes that non-sugar sweeteners (such as aspartame, acesulfame-K, sucralose, and steviol "
            "glycosides) eliminate free sugar calories in zero-sugar beverages, which can reduce short-term "
            "sugar intake, but advises against relying on non-sugar sweeteners for long-term weight control "
            "or chronic disease prevention. Unsweetened options such as plain water or 100% tender coconut water "
            "with zero added sugar remain preferable for regular hydration."
        ),
    },
    {
        "source_org": "Peer-Reviewed / ICMR-NIN",
        "document_title": "Cocoa Flavanols, Dark Chocolate Composition, and Sugar Trade-offs",
        "source_url": "https://pubmed.ncbi.nlm.nih.gov/",
        "topic_tag": "chocolate_and_cocoa",
        "chunk_index": 0,
        "chunk_text": (
            "Nutritional studies show that dark chocolates with 70% or higher cocoa solids provide substantially "
            "more dietary fibre, iron, magnesium, and cocoa flavanols per 100g—with roughly half the added sugar—than "
            "milk or caramel chocolate bars. However, cocoa butter still contributes significant saturated fat and "
            "calories (~530-565 kcal/100g), so portion awareness remains important even for high-cocoa dark chocolate."
        ),
    },
]


async def ingest_scientific_chunks(
    session: AsyncSession,
    *,
    skip_embeddings: bool = True,
) -> dict[str, int]:
    """Idempotently ingest FSSAI, ICMR-NIN, and WHO reference chunks (deterministic)."""
    _ = skip_embeddings
    inserted = 0
    updated = 0

    for item in SCIENTIFIC_CHUNKS_DATA:
        existing = await session.scalar(
            select(ScientificChunk).where(
                ScientificChunk.source_org == item["source_org"],
                ScientificChunk.document_title == item["document_title"],
                ScientificChunk.chunk_index == item["chunk_index"],
            )
        )

        if existing is None:
            session.add(
                ScientificChunk(
                    source_org=item["source_org"],
                    document_title=item["document_title"],
                    source_url=item.get("source_url"),
                    topic_tag=item["topic_tag"],
                    chunk_index=item["chunk_index"],
                    chunk_text=item["chunk_text"],
                    embedding=None,
                )
            )
            inserted += 1
        else:
            existing.source_url = item.get("source_url")
            existing.topic_tag = item["topic_tag"]
            existing.chunk_text = item["chunk_text"]
            updated += 1

    await session.commit()
    return {
        "inserted": inserted,
        "updated": updated,
        "total": len(SCIENTIFIC_CHUNKS_DATA),
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest FSSAI/ICMR-NIN/WHO RAG docs.")
    parser.add_argument(
        "--skip-embeddings",
        action="store_true",
        help="Insert scientific chunks without calling embedding APIs.",
    )
    args = parser.parse_args()

    await init_db()
    async with async_session_factory() as session:
        stats = await ingest_scientific_chunks(session, skip_embeddings=args.skip_embeddings)
    print(f"Ingested scientific RAG chunks: {stats}")


if __name__ == "__main__":
    asyncio.run(main())
