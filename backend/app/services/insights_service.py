"""Deterministic FSSAI / ICMR-NIN / WHO contextual scientific insight matching.

Replaces standalone runtime chatbot/RAG generation with fast, verifiable,
flag-driven scientific insight cards surfaced directly on Product Details and
Side-by-Side Comparison screens.
"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product
from app.models.rag import ScientificChunk


@dataclass(frozen=True, slots=True)
class ScientificInsight:
    """Verified regulatory or public-health insight matched to a product."""

    topic_tag: str
    title: str
    summary: str
    source_org: str
    document_title: str
    source_url: str | None


@dataclass(frozen=True, slots=True)
class HabitUpgradeLadder:
    """Category-aware, non-preachy 3-step Habit Upgrade Ladder (zero fake scores)."""

    category: str
    headline: str
    starting_point: str
    better_packaged_swap: str
    whole_food_upgrade: str
    practical_tip: str


_HABIT_LADDERS: dict[str, HabitUpgradeLadder] = {
    "chocolate_and_confectionery": HabitUpgradeLadder(
        category="chocolate_and_confectionery",
        headline="Level Up Your Chocolate Habit",
        starting_point="Sugar-heavy caramel, nougat, or hydrogenated-fat candy bars",
        better_packaged_swap="70%+ cocoa dark chocolate or nut-studded bars with lower added sugar",
        whole_food_upgrade="Stuffed dates with roasted almonds or cocoa-dusted walnuts",
        practical_tip="Check cocoa solids % first—higher cocoa usually means less added sugar and more natural fibre.",
    ),
    "biscuits_and_cookies": HabitUpgradeLadder(
        category="biscuits_and_cookies",
        headline="Level Up Your Tea-Time Biscuit Habit",
        starting_point="Refined wheat flour (maida) cream-filled or high-sugar glucose biscuits",
        better_packaged_swap="Zero-maida whole-wheat, oats, or millet digestive biscuits",
        whole_food_upgrade="Roasted makhana, homemade oats-jaggery bites, or fruit with a handful of nuts",
        practical_tip="Look for whole wheat (atta), oats, or ragi as the very first ingredient on the pack.",
    ),
    "chips_and_savoury": HabitUpgradeLadder(
        category="chips_and_savoury",
        headline="Level Up Your Crunchy Snack Habit",
        starting_point="Deep-fried palmolein chips or high-sodium extruded masala snacks",
        better_packaged_swap="Baked multigrain chips or popped chips in sunflower/olive/rice bran oil",
        whole_food_upgrade="Dry-roasted makhana, spiced roasted chana, or lightly salted peanuts",
        practical_tip="Even baked snacks can carry high sodium in seasoning—compare sodium per 100g.",
    ),
    "ice_cream_and_frozen_desserts": HabitUpgradeLadder(
        category="ice_cream_and_frozen_desserts",
        headline="Level Up Your Frozen Treat Habit",
        starting_point="Vegetable-oil frozen desserts with high added sugar",
        better_packaged_swap="Real dairy milk-fat ice cream or higher-protein, lower-added-sugar tubs",
        whole_food_upgrade="Thick probiotic dahi with ripe mango/berries or frozen banana nice-cream",
        practical_tip="Check the front label under FSSAI rules: 'Ice Cream' uses dairy fat, while 'Frozen Dessert' uses vegetable oil.",
    ),
    "packaged_beverages": HabitUpgradeLadder(
        category="packaged_beverages",
        headline="Level Up Your Refreshment Habit",
        starting_point="Sugar-sweetened sodas, colas, or reconstituted fruit drinks with added sugar",
        better_packaged_swap="100% tender coconut water or cold-pressed juice with zero added sugar",
        whole_food_upgrade="Fresh tender coconut water, homemade salted chaas, or nimbu pani",
        practical_tip="Liquid added sugars spike intake quickly without fullness—prefer 0g added sugar drinks.",
    ),
    "breakfast_cereals_and_bars": HabitUpgradeLadder(
        category="breakfast_cereals_and_bars",
        headline="Level Up Your Breakfast Habit",
        starting_point="Sugar-frosted refined corn flakes or candy-coated granola bars",
        better_packaged_swap="Unsweetened rolled oats, whole-grain muesli, or low-sugar nut/seed bars",
        whole_food_upgrade="Warm vegetable poha with peanuts, daliya porridge, or moong dal chilla",
        practical_tip="Aim for higher fibre and protein per 100g while keeping added sugar near single digits.",
    ),
    "dairy_and_spreads": HabitUpgradeLadder(
        category="dairy_and_spreads",
        headline="Level Up Your Dairy & Spreads Habit",
        starting_point="Palm-oil chocolate spreads or heavily sweetened fruit yogurts",
        better_packaged_swap="100% roasted peanut/almond butter or plain unsweetened dahi & paneer",
        whole_food_upgrade="Homemade hung-curd dip, fresh paneer cubes, or stone-ground nut chutney",
        practical_tip="Single-ingredient nut butters deliver protein and healthy fats without palm oil or added sugar.",
    ),
    "instant_and_ready_to_eat": HabitUpgradeLadder(
        category="instant_and_ready_to_eat",
        headline="Level Up Your Quick-Meal Habit",
        starting_point="Deep-fried maida instant noodles with high-sodium tastemakers",
        better_packaged_swap="Whole-wheat (atta) noodles or lower-sodium soups paired with extra veggies",
        whole_food_upgrade="10-minute pressure-cooker vegetable khichdi, suji upma, or curd rice",
        practical_tip="Using half the seasoning sachet and tossing in peas/paneer immediately improves sodium and protein balance.",
    ),
}


def get_habit_upgrade_ladder(category: str | None) -> HabitUpgradeLadder | None:
    """Return the educational Habit Upgrade Ladder for a canonical category."""
    if not category:
        return None
    return _HABIT_LADDERS.get(category)


# Authoritative fallback map aligned with scripts/ingest_rag_docs.py when DB chunks aren't seeded
_DEFAULT_INSIGHT_CATALOG: dict[str, tuple[str, str, str, str, str]] = {
    "ice_cream_vs_frozen_dessert": (
        "Ice Cream vs. Frozen Dessert (FSSAI Standard)",
        "Under FSSAI regulations in India, 'Ice Cream' must derive its fat from dairy milk/cream, whereas products substituting milk fat with edible vegetable oils (such as palmolein) must be labelled 'Frozen Dessert'.",
        "FSSAI",
        "Food Safety and Standards (Food Products Standards) — Dairy Products & Analogues",
        "https://www.fssai.gov.in/cms/food-safety-and-standards-regulations.php",
    ),
    "oils_and_fats": (
        "Palm Oil vs. Unsaturated Plant Oils",
        "ICMR-NIN notes palm oil contains ~45-50% saturated fat (palmitic acid) and ~40% MUFA—higher in saturated fat than sunflower or rice bran oil, but free of trans fat unless partially hydrogenated.",
        "ICMR-NIN",
        "Dietary Guidelines for Indians (2024) — Fats, Oils and Palm Oil",
        "https://www.nin.res.in/dietaryguidelines/index.html",
    ),
    "saturated_and_trans_fats": (
        "Saturated & Trans Fat Guidance",
        "WHO advises keeping saturated fat under 10% of daily energy and eliminating industrial trans fats (partially hydrogenated oils). FSSAI caps industrial trans fat in Indian foods at <=2% of total fat.",
        "WHO / FSSAI",
        "WHO Saturated & Trans-Fatty Acids Guideline / FSSAI Trans Fat Cap",
        "https://www.who.int/publications/i/item/9789240073630",
    ),
    "added_sugars": (
        "Added Sugar Daily Context",
        "ICMR-NIN (2024) and WHO recommend keeping added/free sugars under 5% of daily energy (~20-25g/day for a 2,000 kcal diet), prioritizing low-added-sugar swaps over sugary snacks and drinks.",
        "ICMR-NIN / WHO",
        "Dietary Guidelines for Indians (2024) & WHO Free Sugars Guideline",
        "https://www.who.int/publications/i/item/9789241549028",
    ),
    "sweeteners_and_beverages": (
        "Non-Sugar Sweeteners Context",
        "WHO notes non-sugar sweeteners (like aspartame or acesulfame-K) eliminate free sugar calories in zero-sugar drinks, though unsweetened options like water or 100% coconut water are preferable regularly.",
        "WHO",
        "Use of non-sugar sweeteners: WHO guideline",
        "https://www.who.int/publications/i/item/9789240073616",
    ),
    "sodium": (
        "Sodium & Salt Awareness",
        "WHO and ICMR-NIN recommend <2,000 mg sodium/day (<5g salt). Checking sodium per 100g helps spot lower-sodium options across chips, extruded snacks, and instant noodles.",
        "WHO / ICMR-NIN",
        "Guideline: Sodium intake for adults and children",
        "https://www.who.int/publications/i/item/9789241504836",
    ),
    "fibre_and_whole_grains": (
        "Whole Grains & Dietary Fibre",
        "WHO recommends >=25g/day of dietary fibre from whole foods. Checking whether atta, oats, or millets appear before refined flour (maida) signals stronger grain quality.",
        "WHO",
        "Carbohydrate intake for adults and children — Dietary Fibre & Whole Grains",
        "https://www.who.int/publications/i/item/9789240073593",
    ),
    "chocolate_and_cocoa": (
        "Cocoa Solids vs. Added Sugar",
        "Higher-cocoa dark chocolates (70%+) generally provide more cocoa flavanols and dietary fibre with less added sugar than milk chocolate bars, though cocoa butter remains energy-dense.",
        "Peer-Reviewed / ICMR-NIN",
        "Cocoa Flavanols, Dark Chocolate Composition, and Sugar Trade-offs",
        "https://pubmed.ncbi.nlm.nih.gov/",
    ),
    "food_labelling": (
        "Undeclared Label Fields (NULL != 0)",
        "Under FSSAI Labelling Regulations (2020), optional fields omitted on older or small packs (e.g., dietary fibre or added sugars) are treated by Rankwise as undeclared rather than assumed zero.",
        "FSSAI",
        "Food Safety and Standards (Labelling and Display) Regulations, 2020",
        "https://www.fssai.gov.in/cms/food-safety-and-standards-regulations.php",
    ),
}

_TOPIC_TITLES: dict[str, str] = {
    k: v[0] for k, v in _DEFAULT_INSIGHT_CATALOG.items()
}


def _select_relevant_topics(products: list[Product]) -> list[str]:
    """Deterministically pick up to 4 most relevant scientific topic tags for products."""
    topics: list[str] = []

    def add_topic(tag: str) -> None:
        if tag not in topics:
            topics.append(tag)

    for prod in products:
        ing = (prod.ingredients_raw or "").lower()
        flags = prod.ingredient_flags or {}

        if prod.category == "ice_cream_and_frozen_desserts":
            add_topic("ice_cream_vs_frozen_dessert")

        if "hydrogenated" in ing or flags.get("contains_hydrogenated_fat") or (
            prod.trans_fat_g is not None and prod.trans_fat_g > 0.0
        ):
            add_topic("saturated_and_trans_fats")

        if "palm" in ing or flags.get("oil_type") == "palm":
            add_topic("oils_and_fats")

        if flags.get("contains_artificial_sweeteners") or any(
            s in ing for s in ("aspartame", "acesulfame", "sucralose", "steviol")
        ):
            add_topic("sweeteners_and_beverages")

        if (
            (prod.added_sugars_g is not None and prod.added_sugars_g >= 10.0)
            or (prod.total_sugars_g is not None and prod.total_sugars_g >= 15.0)
            or prod.category == "packaged_beverages"
        ):
            add_topic("added_sugars")

        if (
            (prod.sodium_mg is not None and prod.sodium_mg >= 400.0)
            or prod.category in ("chips_and_savoury", "instant_and_ready_to_eat")
        ):
            add_topic("sodium")

        if prod.category in ("biscuits_and_cookies", "breakfast_cereals_and_bars"):
            add_topic("fibre_and_whole_grains")

        if prod.category == "chocolate_and_confectionery":
            add_topic("chocolate_and_cocoa")

        if prod.completeness_score < 0.9:
            add_topic("food_labelling")

    return topics[:4]


async def match_scientific_insights(
    session: AsyncSession,
    products: list[Product],
) -> list[ScientificInsight]:
    """Return verified FSSAI/ICMR-NIN/WHO insight cards matching the given products."""
    topic_tags = _select_relevant_topics(products)
    if not topic_tags:
        return []

    rows = list(
        (
            await session.scalars(
                select(ScientificChunk).where(ScientificChunk.topic_tag.in_(topic_tags))
            )
        ).all()
    )
    by_topic: dict[str, ScientificChunk] = {}
    for row in rows:
        if row.topic_tag not in by_topic:
            by_topic[row.topic_tag] = row

    insights: list[ScientificInsight] = []
    for tag in topic_tags:
        chunk = by_topic.get(tag)
        if chunk is not None:
            insights.append(
                ScientificInsight(
                    topic_tag=tag,
                    title=_TOPIC_TITLES.get(tag, tag.replace("_", " ").title()),
                    summary=chunk.chunk_text,
                    source_org=chunk.source_org,
                    document_title=chunk.document_title,
                    source_url=chunk.source_url,
                )
            )
        elif tag in _DEFAULT_INSIGHT_CATALOG:
            title, summary, org, doc_title, url = _DEFAULT_INSIGHT_CATALOG[tag]
            insights.append(
                ScientificInsight(
                    topic_tag=tag,
                    title=title,
                    summary=summary,
                    source_org=org,
                    document_title=doc_title,
                    source_url=url,
                )
            )

    return insights
