"""100% Deterministic, E-Commerce Grade Search & Craving Engine.

Zero external LLM calls or token quotas. Combines:
    - Multi-field weighted matching across name, brand, category, subcategory,
      ingredients, and pre-indexed `search_tags`.
    - Typo-tolerant fuzzy matching (Levenshtein edit-distance <= 2 and similarity ratio).
    - Sensory/craving adjective expansion (e.g., "hot", "spicy", "creamy",
      "chocolatey and crunchy", "refreshing") across all 8 Indian categories.
    - Composite relevance + deterministic Rankwise Score ranking.
"""

from dataclasses import dataclass, field
from difflib import SequenceMatcher
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product
from app.services.normalizer import extract_search_tags
from app.services.scoring_engine import CATEGORY_PROFILES, CanonicalCategory

_WORD_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS = {
    "a", "an", "and", "am", "are", "as", "at", "be", "but", "by", "craving",
    "do", "does", "eat", "feel", "for", "from", "give", "good", "have", "i",
    "im", "in", "into", "is", "it", "like", "looking", "me", "much", "my",
    "need", "of", "on", "or", "please", "show", "some", "something", "that",
    "the", "to", "too", "want", "what", "which", "with", "without",
}

# Maps everyday craving adjectives/nouns to canonical search tags & categories
_ADJECTIVE_EXPANSIONS: dict[str, tuple[set[str], set[CanonicalCategory]]] = {
    "hot": (
        {"hot", "spicy", "masala", "savory"},
        {"instant_and_ready_to_eat", "chips_and_savoury"},
    ),
    "spicy": (
        {"spicy", "hot", "masala", "tangy"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "masala": (
        {"masala", "spicy", "hot"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "creamy": (
        {"creamy", "smooth"},
        {"ice_cream_and_frozen_desserts", "dairy_and_spreads", "chocolate_and_confectionery"},
    ),
    "cold": (
        {"cold", "refreshing"},
        {"ice_cream_and_frozen_desserts", "packaged_beverages"},
    ),
    "refreshing": (
        {"refreshing", "cold", "fizzy"},
        {"packaged_beverages", "ice_cream_and_frozen_desserts"},
    ),
    "chocolatey": (
        {"chocolatey", "cocoa", "dark-chocolate"},
        {"chocolate_and_confectionery", "biscuits_and_cookies", "ice_cream_and_frozen_desserts"},
    ),
    "chocolate": (
        {"chocolatey", "cocoa", "dark-chocolate"},
        {"chocolate_and_confectionery", "biscuits_and_cookies", "ice_cream_and_frozen_desserts"},
    ),
    "choco": (
        {"chocolatey", "cocoa"},
        {"chocolate_and_confectionery", "biscuits_and_cookies"},
    ),
    "cocoa": (
        {"cocoa", "chocolatey", "dark-chocolate"},
        {"chocolate_and_confectionery"},
    ),
    "crunchy": (
        {"crunchy", "crispy"},
        {"chips_and_savoury", "biscuits_and_cookies", "breakfast_cereals_and_bars"},
    ),
    "crispy": (
        {"crispy", "crunchy"},
        {"chips_and_savoury", "biscuits_and_cookies"},
    ),
    "salty": (
        {"salty", "savory"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "savory": (
        {"savory", "salty"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "savoury": (
        {"savory", "salty"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "sweet": (
        {"sweet"},
        {"chocolate_and_confectionery", "ice_cream_and_frozen_desserts", "biscuits_and_cookies"},
    ),
    "baked": (
        {"baked", "roasted", "popped"},
        {"chips_and_savoury", "biscuits_and_cookies"},
    ),
    "nutty": (
        {"nutty"},
        {"chocolate_and_confectionery", "dairy_and_spreads", "chips_and_savoury", "breakfast_cereals_and_bars"},
    ),
    "tangy": (
        {"tangy", "fruity"},
        {"chips_and_savoury", "packaged_beverages", "instant_and_ready_to_eat"},
    ),
    "fruity": (
        {"fruity", "tangy"},
        {"packaged_beverages", "dairy_and_spreads"},
    ),
    "fizzy": (
        {"fizzy", "cold", "refreshing"},
        {"packaged_beverages"},
    ),
}

_CATEGORY_SYNONYMS: dict[str, CanonicalCategory] = {
    "chocolate": "chocolate_and_confectionery",
    "chocolates": "chocolate_and_confectionery",
    "candy": "chocolate_and_confectionery",
    "mithai": "chocolate_and_confectionery",
    "biscuit": "biscuits_and_cookies",
    "biscuits": "biscuits_and_cookies",
    "cookie": "biscuits_and_cookies",
    "cookies": "biscuits_and_cookies",
    "rusk": "biscuits_and_cookies",
    "wafer": "biscuits_and_cookies",
    "chips": "chips_and_savoury",
    "chip": "chips_and_savoury",
    "crisps": "chips_and_savoury",
    "nacho": "chips_and_savoury",
    "nachos": "chips_and_savoury",
    "tortilla": "chips_and_savoury",
    "doritos": "chips_and_savoury",
    "namkeen": "chips_and_savoury",
    "snack": "chips_and_savoury",
    "snacks": "chips_and_savoury",
    "nuts": "chips_and_savoury",
    "popcorn": "chips_and_savoury",
    "ice": "ice_cream_and_frozen_desserts",
    "icecream": "ice_cream_and_frozen_desserts",
    "kulfi": "ice_cream_and_frozen_desserts",
    "frozen": "ice_cream_and_frozen_desserts",
    "dessert": "ice_cream_and_frozen_desserts",
    "drink": "packaged_beverages",
    "drinks": "packaged_beverages",
    "beverage": "packaged_beverages",
    "beverages": "packaged_beverages",
    "juice": "packaged_beverages",
    "coconut": "packaged_beverages",
    "soda": "packaged_beverages",
    "cola": "packaged_beverages",
    "breakfast": "breakfast_cereals_and_bars",
    "cereal": "breakfast_cereals_and_bars",
    "cereals": "breakfast_cereals_and_bars",
    "muesli": "breakfast_cereals_and_bars",
    "oats": "breakfast_cereals_and_bars",
    "oatmeal": "breakfast_cereals_and_bars",
    "granola": "breakfast_cereals_and_bars",
    "protein": "breakfast_cereals_and_bars",
    "dairy": "dairy_and_spreads",
    "yogurt": "dairy_and_spreads",
    "curd": "dairy_and_spreads",
    "dahi": "dairy_and_spreads",
    "cheese": "dairy_and_spreads",
    "paneer": "dairy_and_spreads",
    "spread": "dairy_and_spreads",
    "spreads": "dairy_and_spreads",
    "butter": "dairy_and_spreads",
    "peanut": "dairy_and_spreads",
    "jam": "dairy_and_spreads",
    "noodle": "instant_and_ready_to_eat",
    "noodles": "instant_and_ready_to_eat",
    "pasta": "instant_and_ready_to_eat",
    "soup": "instant_and_ready_to_eat",
    "soups": "instant_and_ready_to_eat",
    "sauce": "instant_and_ready_to_eat",
    "ketchup": "instant_and_ready_to_eat",
    "meal": "instant_and_ready_to_eat",
    "instant": "instant_and_ready_to_eat",
}

_KNOWN_VOCAB: tuple[str, ...] = tuple(
    sorted(set(_ADJECTIVE_EXPANSIONS.keys()) | set(_CATEGORY_SYNONYMS.keys()))
)


@dataclass(frozen=True, slots=True)
class CravingIntent:
    """Deterministic craving interpretation extracted without an LLM."""

    categories: list[CanonicalCategory]
    has_category_signal: bool
    keywords: list[str]
    target_tags: list[str]
    texture_tags: list[str]
    flavour_tags: list[str]
    nutritional_focus: list[str]
    fuzzy_corrections: dict[str, str]
    intent_summary: str


@dataclass(frozen=True, slots=True)
class RankedCravingMatch:
    """Product ranked by deterministic relevance + Rankwise Score."""

    product: Product
    relevance_score: float
    combined_score: float
    match_reasons: list[str] = field(default_factory=list)


def _normalize_query(query: str) -> str:
    return " ".join(query.strip().lower().split())


def _levenshtein(a: str, b: str) -> int:
    """Fast iterative Levenshtein edit distance."""
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[j - 1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def _phonetic_norm(word: str) -> str:
    """Normalize common phonetic spelling variants for Indian English food queries."""
    w = word.lower()
    w = w.replace("ck", "c").replace("ph", "f").replace("k", "c").replace("z", "s")
    # Collapse repeated vowels/consonants mildly
    w = re.sub(r"(.)\1+", r"\1", w)
    return w


def _is_fuzzy_token_match(query_tok: str, candidate_tok: str) -> bool:
    """True when two tokens match exactly, by prefix, or within typo tolerance."""
    if query_tok == candidate_tok:
        return True
    if len(query_tok) >= 4 and candidate_tok.startswith(query_tok):
        return True
    if len(query_tok) >= 4 and len(candidate_tok) >= 4:
        max_edits = 1 if len(query_tok) <= 5 else 2
        if abs(len(query_tok) - len(candidate_tok)) <= max_edits:
            if _levenshtein(query_tok, candidate_tok) <= max_edits:
                return True
        if SequenceMatcher(None, query_tok, candidate_tok).ratio() >= 0.80:
            return True
    return False


def _resolve_vocab_typo(token: str) -> str | None:
    """Map a misspelled query token like 'bisket' -> 'biscuit' using vocabulary."""
    if token in _ADJECTIVE_EXPANSIONS or token in _CATEGORY_SYNONYMS:
        return token
    if len(token) < 4:
        return None
    p_tok = _phonetic_norm(token)
    best_word: str | None = None
    best_score = 0.0
    for vocab in _KNOWN_VOCAB:
        # Check both raw and phonetic similarity so 'bisket' -> 'biscuit' (biscet vs biscuit) matches cleanly
        p_voc = _phonetic_norm(vocab)
        dist = min(_levenshtein(token, vocab), _levenshtein(p_tok, p_voc))
        ratio = max(
            SequenceMatcher(None, token, vocab).ratio(),
            SequenceMatcher(None, p_tok, p_voc).ratio(),
        )
        max_edits = 1 if len(token) <= 5 else 2
        if dist <= max_edits and ratio >= 0.72 and ratio > best_score:
            best_score = ratio
            best_word = vocab
    return best_word


def extract_craving_intent(query: str) -> CravingIntent:
    """Deterministically parse craving query, expand adjectives, and fix typos."""
    norm = _normalize_query(query)
    raw_tokens = [tok for tok in _WORD_RE.findall(norm) if tok not in _STOPWORDS]

    expanded_tokens: list[str] = []
    fuzzy_corrections: dict[str, str] = {}
    for tok in raw_tokens:
        expanded_tokens.append(tok)
        corrected = _resolve_vocab_typo(tok)
        if corrected and corrected != tok:
            fuzzy_corrections[tok] = corrected
            expanded_tokens.append(corrected)

    cat_votes: dict[CanonicalCategory, int] = {}
    target_tags: set[str] = set()

    if "ice cream" in norm or "ice-cream" in norm:
        cat_votes["ice_cream_and_frozen_desserts"] = (
            cat_votes.get("ice_cream_and_frozen_desserts", 0) + 3
        )
        target_tags.update({"creamy", "cold", "sweet"})
    if "cold drink" in norm:
        cat_votes["packaged_beverages"] = cat_votes.get("packaged_beverages", 0) + 3
        target_tags.update({"cold", "refreshing"})

    for tok in expanded_tokens:
        if tok in _CATEGORY_SYNONYMS:
            cat = _CATEGORY_SYNONYMS[tok]
            cat_votes[cat] = cat_votes.get(cat, 0) + 2
        if tok in _ADJECTIVE_EXPANSIONS:
            adj_tags, adj_cats = _ADJECTIVE_EXPANSIONS[tok]
            target_tags.update(adj_tags)
            for cat in adj_cats:
                cat_votes[cat] = cat_votes.get(cat, 0) + 1

    # Nutritional preferences
    nutritional_focus: list[str] = []
    if any(
        p in norm
        for p in (
            "low sugar", "less sugar", "without too much sugar", "no sugar",
            "zero sugar", "no added sugar", "not too sweet", "healthier", "healthy",
        )
    ):
        nutritional_focus.append("low_sugar")
        target_tags.add("low-sugar")
    if any(p in norm for p in ("high protein", "more protein", "protein")):
        nutritional_focus.append("high_protein")
        target_tags.add("high-protein")
    if any(p in norm for p in ("high fibre", "high fiber", "fibre", "fiber", "whole grain")):
        nutritional_focus.append("high_fibre")
        target_tags.add("high-fibre")
    if any(p in norm for p in ("low sodium", "less salt", "low salt")):
        nutritional_focus.append("low_sodium")
        target_tags.add("low-sodium")
    if any(p in norm for p in ("low calorie", "low cal", "light")):
        nutritional_focus.append("low_calorie")
        target_tags.add("low-calorie")

    if cat_votes:
        sorted_cats = sorted(cat_votes.items(), key=lambda item: item[1], reverse=True)
        matched_categories = [cat for cat, _ in sorted_cats[:4]]
    else:
        matched_categories = list(CATEGORY_PROFILES.keys())

    texture_tags = sorted(
        target_tags & {"crunchy", "crispy", "creamy", "smooth", "cold", "refreshing", "fizzy", "baked", "roasted", "popped"}
    )
    flavour_tags = sorted(
        target_tags & {"hot", "spicy", "masala", "chocolatey", "cocoa", "dark-chocolate", "sweet", "salty", "savory", "tangy", "fruity", "nutty"}
    )

    summary_cats = ", ".join(c.replace("_", " ") for c in matched_categories[:2])
    summary = f"Matched {summary_cats}"
    if target_tags:
        summary += f" · tags: {', '.join(sorted(target_tags)[:4])}"
    if fuzzy_corrections:
        corr_str = ", ".join(f"{k}->{v}" for k, v in fuzzy_corrections.items())
        summary += f" (typo match: {corr_str})"

    return CravingIntent(
        categories=matched_categories,
        has_category_signal=bool(cat_votes),
        keywords=sorted(set(expanded_tokens)),
        target_tags=sorted(target_tags),
        texture_tags=texture_tags,
        flavour_tags=flavour_tags,
        nutritional_focus=nutritional_focus,
        fuzzy_corrections=fuzzy_corrections,
        intent_summary=summary,
    )


def _get_product_tags(product: Product) -> set[str]:
    if product.search_tags:
        return {str(t).lower() for t in product.search_tags}
    return set(
        extract_search_tags(
            name=product.name,
            brand=product.brand,
            category=product.category,
            subcategory=product.subcategory,
            description=product.description,
            ingredients_raw=product.ingredients_raw,
            ingredient_flags=product.ingredient_flags,
            calories_kcal=product.calories_kcal,
            total_sugars_g=product.total_sugars_g,
            added_sugars_g=product.added_sugars_g,
            protein_g=product.protein_g,
            fibre_g=product.fibre_g,
            sodium_mg=product.sodium_mg,
        )
    )


def score_product_relevance(
    product: Product,
    intent: CravingIntent,
) -> tuple[float, list[str]]:
    """Multi-field weighted + typo-tolerant relevance scorer (0–100)."""
    score = 0.0
    reasons: list[str] = []

    prod_tags = _get_product_tags(product)
    name_low = product.name.lower()
    brand_low = product.brand.lower()
    sub_low = (product.subcategory or "").lower()
    cat_low = product.category.replace("_", " ").lower()
    ing_low = (product.ingredients_raw or "").lower()

    name_tokens = _WORD_RE.findall(name_low)
    brand_tokens = _WORD_RE.findall(brand_low)
    sub_tokens = _WORD_RE.findall(f"{sub_low} {cat_low}")
    ing_tokens = _WORD_RE.findall(ing_low)

    # 1. Indexed search_tags match (primary sensory/adjective signal)
    tag_hits = sorted(set(intent.target_tags) & prod_tags)
    if tag_hits:
        score += min(42.0, 20.0 * len(tag_hits))
        reasons.append(f"Matches {', '.join(tag_hits[:3])}")

    # 2. Category alignment (only award when query actually carried category/adjective signal)
    if intent.has_category_signal and product.category in intent.categories:
        idx = intent.categories.index(product.category)  # type: ignore[arg-type]
        cat_pts = 24.0 if idx == 0 else (18.0 if idx == 1 else 12.0)
        score += cat_pts
        if not tag_hits:
            reasons.append(f"In {product.category.replace('_', ' ')}")

    # 3. Multi-field weighted exact + fuzzy token matching
    exact_field_hits = 0
    fuzzy_field_hits = 0
    matched_terms: list[str] = []

    for kw in intent.keywords:
        if len(kw) < 2:
            continue
        hit = False
        if re.search(rf"\b{re.escape(kw)}", name_low):
            score += 26.0
            hit = True
            exact_field_hits += 1
        elif any(_is_fuzzy_token_match(kw, nt) for nt in name_tokens):
            score += 16.0
            hit = True
            fuzzy_field_hits += 1

        if re.search(rf"\b{re.escape(kw)}", brand_low) or any(
            _is_fuzzy_token_match(kw, bt) for bt in brand_tokens
        ):
            score += 18.0
            hit = True

        if (
            re.search(rf"\b{re.escape(kw)}", sub_low)
            or kw in cat_low
            or any(_is_fuzzy_token_match(kw, st) for st in sub_tokens)
        ):
            score += 14.0
            hit = True

        if re.search(rf"\b{re.escape(kw)}", ing_low) or any(
            _is_fuzzy_token_match(kw, it) for it in ing_tokens[:40]
        ):
            score += 8.0
            hit = True

        if hit and kw not in matched_terms:
            matched_terms.append(kw)

    if matched_terms:
        reasons.append(f"Matches '{', '.join(matched_terms[:3])}'")
    if fuzzy_field_hits > 0 and exact_field_hits == 0 and intent.fuzzy_corrections:
        reasons.append("Fuzzy typo match")

    # 4. Nutritional preference alignment (strict NULL safety)
    for focus in intent.nutritional_focus:
        if focus == "low_sugar":
            if product.added_sugars_g is not None and product.added_sugars_g <= 10.0:
                score += 15.0
                reasons.append(f"Low added sugar ({product.added_sugars_g:g}g)")
            elif product.total_sugars_g is not None and product.total_sugars_g <= 10.0:
                score += 9.0
                reasons.append(f"Moderate total sugar ({product.total_sugars_g:g}g)")
        elif focus == "high_protein" and product.protein_g is not None and product.protein_g >= 8.0:
            score += 15.0
            reasons.append(f"High protein ({product.protein_g:g}g)")
        elif focus == "high_fibre" and product.fibre_g is not None and product.fibre_g >= 5.0:
            score += 15.0
            reasons.append(f"High fibre ({product.fibre_g:g}g)")
        elif focus == "low_sodium" and product.sodium_mg is not None and product.sodium_mg <= 400.0:
            score += 15.0
            reasons.append(f"Lower sodium ({product.sodium_mg:g}mg)")
        elif focus == "low_calorie" and product.calories_kcal is not None and product.calories_kcal <= 150.0:
            score += 12.0
            reasons.append(f"Lower calorie ({product.calories_kcal:g} kcal)")

    # 5. Guardrail: if user explicitly asked for sensory descriptors (e.g., "hot", "chocolatey", "creamy")
    # and the product misses ALL target tags & keyword hits, strongly demote it.
    if intent.target_tags and not tag_hits and not matched_terms:
        score *= 0.25

    return min(100.0, round(score, 2)), reasons


async def search_by_craving(
    session: AsyncSession,
    query: str,
    *,
    market: str = "IN",
    limit: int = 10,
) -> tuple[CravingIntent, list[RankedCravingMatch]]:
    """Fast deterministic craving & adjective search across all Indian products."""
    intent = extract_craving_intent(query)

    stmt = select(Product).where(Product.market == market.upper())
    candidates = list((await session.scalars(stmt)).all())

    matches: list[RankedCravingMatch] = []
    for prod in candidates:
        relevance, reasons = score_product_relevance(prod, intent)
        if relevance < 16.0:
            continue

        rw_score = float(prod.rankwise_score) if prod.rankwise_score is not None else 40.0
        combined = round(relevance * 0.65 + rw_score * 0.35, 2)
        matches.append(
            RankedCravingMatch(
                product=prod,
                relevance_score=relevance,
                combined_score=combined,
                match_reasons=reasons,
            )
        )

    matches.sort(
        key=lambda m: (
            m.combined_score,
            m.relevance_score,
            m.product.rankwise_score or 0.0,
        ),
        reverse=True,
    )
    return intent, matches[:limit]


async def fuzzy_search_products(
    session: AsyncSession,
    *,
    query: str,
    category: str | None = None,
    market: str | None = None,
    sort_by: str = "score_desc",
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[Product]]:
    """Typo-tolerant, multi-field product search for GET /api/v1/products?q=..."""
    stmt = select(Product)
    if category:
        stmt = stmt.where(Product.category == category)
    if market:
        stmt = stmt.where(Product.market == market.upper())

    candidates = list((await session.scalars(stmt)).all())
    intent = extract_craving_intent(query)

    scored: list[tuple[float, Product]] = []
    norm_q = _normalize_query(query)
    for prod in candidates:
        relevance, _ = score_product_relevance(prod, intent)
        # Boost direct phrase substring matches in name or brand
        if norm_q in prod.name.lower() or norm_q in prod.brand.lower():
            relevance += 35.0
        if relevance >= 14.0:
            scored.append((relevance, prod))

    if sort_by == "score_desc":
        scored.sort(
            key=lambda item: (
                item[0] * 0.6 + (item[1].rankwise_score or 0.0) * 0.4,
                item[1].name,
            ),
            reverse=True,
        )
    elif sort_by == "score_asc":
        scored.sort(
            key=lambda item: (
                item[1].rankwise_score is None,
                item[1].rankwise_score or 0.0,
                -item[0],
            )
        )
    else:
        scored.sort(key=lambda item: item[1].name.lower())

    total = len(scored)
    page = [prod for _, prod in scored[offset : offset + limit]]
    return total, page


@dataclass(frozen=True, slots=True)
class ShelfMatchResult:
    """Result of resolving a single physical shop-shelf item."""

    input_query: str
    match_type: str  # "exact" | "closest_sibling" | "unmatched"
    matched_note: str | None
    product: Product | None
    confidence: float


def _shelf_token_matches(q_tok: str, cand_tokens: list[str], cand_text: str) -> bool:
    if q_tok in cand_tokens or re.search(rf"\b{re.escape(q_tok)}", cand_text):
        return True
    # Handle plural/possessive like lays <-> lay's
    if len(q_tok) >= 4 and q_tok.endswith("s") and q_tok[:-1] in cand_tokens:
        return True
    return any(_is_fuzzy_token_match(q_tok, ct) for ct in cand_tokens)


async def resolve_shelf_items(
    session: AsyncSession,
    items: list[dict[str, Any]],
    *,
    market: str = "IN",
) -> list[ShelfMatchResult]:
    """Match 2-6 physical shelf items to exact products or closest category/brand siblings."""
    all_products = list(
        (await session.scalars(select(Product).where(Product.market == market.upper()))).all()
    )
    by_id = {str(p.id): p for p in all_products}

    results: list[ShelfMatchResult] = []
    for entry in items:
        raw_pid = entry.get("product_id")
        raw_query = str(entry.get("query") or "").strip()

        if raw_pid is not None:
            pid_str = str(raw_pid)
            exact_prod = by_id.get(pid_str)
            if exact_prod is not None:
                results.append(
                    ShelfMatchResult(
                        input_query=raw_query or exact_prod.name,
                        match_type="exact",
                        matched_note=None,
                        product=exact_prod,
                        confidence=1.0,
                    )
                )
                continue

        if not raw_query:
            results.append(
                ShelfMatchResult(
                    input_query="",
                    match_type="unmatched",
                    matched_note="Empty shelf item query.",
                    product=None,
                    confidence=0.0,
                )
            )
            continue

        norm_q = _normalize_query(raw_query.replace("'", " "))
        q_tokens = [
            t for t in _WORD_RE.findall(norm_q)
            if t not in _STOPWORDS and len(t) >= 2
        ]
        if not q_tokens:
            results.append(
                ShelfMatchResult(
                    input_query=raw_query,
                    match_type="unmatched",
                    matched_note="No searchable tokens in query.",
                    product=None,
                    confidence=0.0,
                )
            )
            continue

        intent = extract_craving_intent(raw_query)
        best_prod: Product | None = None
        best_score = 0.0
        best_rel_score = 0.0
        best_token_coverage = 0.0
        best_brand_or_name_hits = 0

        for prod in all_products:
            name_clean = prod.name.lower().replace("'", " ")
            brand_clean = prod.brand.lower().replace("'", " ")
            sub_clean = (prod.subcategory or "").lower().replace("'", " ")
            combined_text = f"{brand_clean} {name_clean} {sub_clean}"
            cand_tokens = _WORD_RE.findall(combined_text)

            matched_count = sum(
                1 for qt in q_tokens if _shelf_token_matches(qt, cand_tokens, combined_text)
            )
            coverage = matched_count / len(q_tokens)

            bn_tokens = _WORD_RE.findall(f"{brand_clean} {name_clean}")
            bn_hits = sum(
                1 for qt in q_tokens if _shelf_token_matches(qt, bn_tokens, f"{brand_clean} {name_clean}")
            )

            rel_score, _ = score_product_relevance(prod, intent)
            phrase_bonus = 40.0 if norm_q in combined_text else 0.0
            tortilla_bonus = (
                18.0
                if ("nacho" in norm_q or "doritos" in norm_q) and "tortilla" in combined_text
                else 0.0
            )
            candidate_score = (
                coverage * 60.0 + bn_hits * 15.0 + rel_score * 0.4 + phrase_bonus + tortilla_bonus
            )

            # Prefer exact/high-coverage over random score ties
            if candidate_score > best_score:
                best_score = candidate_score
                best_rel_score = rel_score
                best_prod = prod
                best_token_coverage = coverage
                best_brand_or_name_hits = bn_hits

        if best_prod is None or (best_brand_or_name_hits == 0 and best_rel_score < 20.0):
            results.append(
                ShelfMatchResult(
                    input_query=raw_query,
                    match_type="unmatched",
                    matched_note="No matching food product found in catalog.",
                    product=None,
                    confidence=0.0,
                )
            )
        elif best_token_coverage >= 0.99 or norm_q in f"{best_prod.brand} {best_prod.name}".lower().replace("'", " "):
            results.append(
                ShelfMatchResult(
                    input_query=raw_query,
                    match_type="exact",
                    matched_note=None,
                    product=best_prod,
                    confidence=min(1.0, round(best_token_coverage, 2)),
                )
            )
        else:
            results.append(
                ShelfMatchResult(
                    input_query=raw_query,
                    match_type="closest_sibling",
                    matched_note=(
                        f"Exact variant '{raw_query}' not in database; matched closest available "
                        f"sibling ({best_prod.brand} — {best_prod.name})."
                    ),
                    product=best_prod,
                    confidence=round(best_token_coverage, 2),
                )
            )

    return results
