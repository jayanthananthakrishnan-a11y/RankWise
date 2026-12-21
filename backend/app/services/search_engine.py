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
        {"hot", "spicy", "masala"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "spicy": (
        {"spicy", "hot", "masala"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "spice": (
        {"spicy", "hot", "masala"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "chilli": (
        {"spicy", "hot", "masala"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "chili": (
        {"spicy", "hot", "masala"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "masala": (
        {"masala", "spicy", "hot"},
        {"chips_and_savoury", "instant_and_ready_to_eat"},
    ),
    "cream": (
        {"creamy", "smooth"},
        {"ice_cream_and_frozen_desserts", "dairy_and_spreads", "biscuits_and_cookies"},
    ),
    "creamy": (
        {"creamy", "smooth"},
        {"ice_cream_and_frozen_desserts", "dairy_and_spreads"},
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
    "chocolaty": (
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
    "gelato": "ice_cream_and_frozen_desserts",
    "sorbet": "ice_cream_and_frozen_desserts",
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
    "bar": "breakfast_cereals_and_bars",
    "bars": "breakfast_cereals_and_bars",
    "dates": "breakfast_cereals_and_bars",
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
    locked_categories: tuple[CanonicalCategory, ...] = ()
    phrase_locked_categories: tuple[CanonicalCategory, ...] = ()
    literal_phrases: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RankedCravingMatch:
    """Product ranked by deterministic relevance + Rankwise Score."""

    product: Product
    relevance_score: float
    combined_score: float
    match_reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class CravingSearchResult:
    """Paginated, sorted, and category-summarized craving search result."""

    intent: CravingIntent
    total_matches: int
    category_counts: dict[str, int]
    matches: list[RankedCravingMatch]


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


_FUZZY_FALSE_PAIRS: set[frozenset[str]] = {
    frozenset(("masala", "marsala")),
    frozenset(("butter", "bitter")),
    frozenset(("spice", "slice")),
    frozenset(("hot", "not")),
    frozenset(("hot", "oat")),
    frozenset(("hot", "oats")),
}

_SENSORY_EXACT_TOKENS: set[str] = {
    "hot", "spicy", "spice", "masala", "chilli", "chili",
    "sweet", "cold", "creamy", "crunchy", "crispy", "tangy", "salty",
}

_HEAT_COMPATIBLE_CATEGORIES: set[CanonicalCategory] = {
    "chips_and_savoury",
    "instant_and_ready_to_eat",
}

_EXPLICIT_HEAT_NAME_RE = re.compile(
    r"\b(?:spicy|chill?i|jalapeno|schezwan|szechuan|peri[\s-]*peri|masala|"
    r"teekha|chatpata|tandoori|\bhot\b(?!\s*(?:chocolate|cocoa|fudge|caramel|milk|coffee)))\b",
    re.IGNORECASE,
)


def _is_fuzzy_token_match(query_tok: str, candidate_tok: str) -> bool:
    """True when two tokens match exactly, by prefix, or within strict typo tolerance."""
    if query_tok == candidate_tok:
        return True
    if frozenset((query_tok, candidate_tok)) in _FUZZY_FALSE_PAIRS:
        return False
    # Never fuzzy-match sensory/flavour keywords (e.g. 'masala' must never match 'marsala')
    if query_tok in _SENSORY_EXACT_TOKENS:
        return len(query_tok) >= 5 and candidate_tok.startswith(query_tok)
    if len(query_tok) >= 4 and candidate_tok.startswith(query_tok):
        return True
    if len(query_tok) >= 5 and len(candidate_tok) >= 5:
        max_edits = 1 if len(query_tok) <= 7 else 2
        if abs(len(query_tok) - len(candidate_tok)) <= max_edits:
            if _levenshtein(query_tok, candidate_tok) <= max_edits:
                return True
        if SequenceMatcher(None, query_tok, candidate_tok).ratio() >= 0.86:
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
        if frozenset((token, vocab)) in _FUZZY_FALSE_PAIRS:
            continue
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
    explicit_noun_categories: list[CanonicalCategory] = []
    phrase_locked_categories: list[CanonicalCategory] = []
    literal_phrases: list[str] = []

    if "ice cream" in norm or "ice-cream" in norm or "icecream" in expanded_tokens:
        cat_votes["ice_cream_and_frozen_desserts"] = (
            cat_votes.get("ice_cream_and_frozen_desserts", 0) + 6
        )
        target_tags.update({"creamy", "cold", "sweet"})
        explicit_noun_categories.append("ice_cream_and_frozen_desserts")
        phrase_locked_categories.append("ice_cream_and_frozen_desserts")
        literal_phrases.extend(["ice cream", "icecream", "kulfi", "frozen dessert"])
        # Prevent isolated "ice" / "cream" tokens from matching random biscuits/noodles
        expanded_tokens = [t for t in expanded_tokens if t not in {"ice", "cream"}]
    if "cold drink" in norm:
        cat_votes["packaged_beverages"] = cat_votes.get("packaged_beverages", 0) + 6
        target_tags.update({"cold", "refreshing"})
        explicit_noun_categories.append("packaged_beverages")
        phrase_locked_categories.append("packaged_beverages")
        literal_phrases.extend(["cold drink", "soft drink", "soda", "cola"])
        expanded_tokens = [t for t in expanded_tokens if t not in {"cold", "drink"}]

    for tok in expanded_tokens:
        if tok in _CATEGORY_SYNONYMS:
            cat = _CATEGORY_SYNONYMS[tok]
            cat_votes[cat] = cat_votes.get(cat, 0) + 2
            # Treat "protein" as a nutritional hint unless paired with no other noun;
            # explicit product nouns (drink, snacks, chips, oats, biscuit, etc.) lock category.
            if tok != "protein" and cat not in explicit_noun_categories:
                explicit_noun_categories.append(cat)
        if tok in _ADJECTIVE_EXPANSIONS:
            adj_tags, adj_cats = _ADJECTIVE_EXPANSIONS[tok]
            target_tags.update(adj_tags)
            for cat in adj_cats:
                cat_votes[cat] = cat_votes.get(cat, 0) + 1

    # When "chocolate" modifies another explicit food noun (e.g. "chocolate cookies", "chocolate oats"),
    # keep the target food category as the lock rather than mixing in chocolate bars.
    if len(explicit_noun_categories) > 1 and "chocolate_and_confectionery" in explicit_noun_categories:
        explicit_noun_categories = [
            c for c in explicit_noun_categories if c != "chocolate_and_confectionery"
        ]

    locked_categories: tuple[CanonicalCategory, ...] = ()
    if phrase_locked_categories:
        locked_categories = tuple(dict.fromkeys(phrase_locked_categories))
    elif explicit_noun_categories:
        locked_categories = tuple(dict.fromkeys(explicit_noun_categories))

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

    if locked_categories:
        matched_categories = list(locked_categories)
    elif cat_votes:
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
        locked_categories=locked_categories,
        phrase_locked_categories=tuple(dict.fromkeys(phrase_locked_categories)),
        literal_phrases=tuple(dict.fromkeys(literal_phrases)),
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


def _strict_product_sort_key(
    product: Product, sort_by: str
) -> tuple[Any, ...]:
    """Global deterministic sort key matching category browsing semantics."""
    name_key = product.name.strip().lower()
    brand_key = product.brand.strip().lower()
    if sort_by == "score_asc":
        return (
            product.rankwise_score is None,
            float(product.rankwise_score) if product.rankwise_score is not None else 0.0,
            name_key,
            brand_key,
        )
    if sort_by == "name_asc":
        return (name_key, brand_key)
    # Default "score_desc": healthiest first (rankwise_score DESC, NULLs last, name ASC)
    return (
        product.rankwise_score is None,
        -(float(product.rankwise_score) if product.rankwise_score is not None else 0.0),
        name_key,
        brand_key,
    )


def _word_match(kw: str, text: str) -> bool:
    """Whole-word match for short tokens (<=4 chars), prefix word-boundary otherwise."""
    if len(kw) <= 4:
        return bool(re.search(rf"\b{re.escape(kw)}\b", text))
    return bool(re.search(rf"\b{re.escape(kw)}", text))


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

    # Strict product-type & phrase lock guard (e.g. "refreshing drink without too much sugar"
    # stays strictly inside packaged_beverages; "hot and spicy snacks" stays in chips_and_savoury).
    active_locks = intent.phrase_locked_categories or intent.locked_categories
    if active_locks and product.category not in active_locks:
        name_sub = f"{name_low} {sub_low}"
        if not (
            intent.literal_phrases
            and any(phrase in name_sub for phrase in intent.literal_phrases)
        ):
            return 0.0, []

    # Strong sensory flavour + category compatibility rules:
    # - Heat/spicy queries ("hot", "spicy", "chilli", "masala") belong in savoury/meal categories
    #   (chips_and_savoury, instant_and_ready_to_eat) unless a product explicitly carries a spicy
    #   descriptor in its actual product name/brand (never fuzzy match, never trace ingredients).
    req_heat = {"hot", "spicy", "masala"} & set(intent.flavour_tags)
    if req_heat:
        if product.category not in _HEAT_COMPATIBLE_CATEGORIES:
            if product.category == "ice_cream_and_frozen_desserts":
                if not re.search(r"\b(?:spicy|chill?i|jalapeno)\b", name_low):
                    return 0.0, []
            elif not _EXPLICIT_HEAT_NAME_RE.search(f"{brand_low} {name_low}"):
                return 0.0, []

        has_heat = bool(req_heat & prod_tags) or any(
            _word_match(k, f"{name_low} {sub_low}")
            for k in (
                "hot", "spicy", "masala", "chilli", "chili",
                "pepper", "peri", "bhujia", "sev", "chatka", "tandoori", "schezwan",
            )
        )
        if not has_heat:
            return 0.0, []

    req_choco = {"chocolatey", "cocoa", "dark-chocolate"} & set(intent.flavour_tags)
    if req_choco:
        has_choco = (
            bool(req_choco & prod_tags)
            or product.category == "chocolate_and_confectionery"
            or any(k in f"{name_low} {sub_low} {ing_low}" for k in ("choco", "cocoa", "cacao"))
        )
        if not has_choco:
            return 0.0, []

    # 1. Indexed search_tags match (primary sensory/adjective signal)
    tag_hits = sorted(set(intent.target_tags) & prod_tags)
    if tag_hits:
        score += min(44.0, 22.0 * len(tag_hits))
        reasons.append(f"Matches {', '.join(tag_hits[:3])}")

    # 2. Category alignment (only award when query actually carried category/adjective signal)
    if intent.has_category_signal and product.category in intent.categories:
        idx = intent.categories.index(product.category)  # type: ignore[arg-type]
        cat_pts = 24.0 if idx == 0 else (18.0 if idx == 1 else 12.0)
        score += cat_pts
        if not tag_hits:
            reasons.append(f"In {product.category.replace('_', ' ')}")

    # 3. Multi-field weighted exact + fuzzy token matching (no loose ingredient substring noise)
    exact_field_hits = 0
    fuzzy_field_hits = 0
    primary_field_hit = False
    matched_terms: list[str] = []

    for kw in intent.keywords:
        if len(kw) < 2:
            continue
        hit = False
        if _word_match(kw, name_low):
            score += 28.0
            hit = True
            primary_field_hit = True
            exact_field_hits += 1
        elif any(_is_fuzzy_token_match(kw, nt) for nt in name_tokens):
            score += 17.0
            hit = True
            primary_field_hit = True
            fuzzy_field_hits += 1

        if _word_match(kw, brand_low) or any(
            _is_fuzzy_token_match(kw, bt) for bt in brand_tokens
        ):
            score += 18.0
            hit = True
            primary_field_hit = True

        if (
            _word_match(kw, sub_low)
            or bool(re.search(rf"\b{re.escape(kw)}\b", cat_low))
            or any(_is_fuzzy_token_match(kw, st) for st in sub_tokens)
        ):
            score += 14.0
            hit = True
            primary_field_hit = True

        # Strict whole-word match in ingredients (never loose prefix/fuzzy hits in ingredients)
        if re.search(rf"\b{re.escape(kw)}\b", ing_low):
            score += 8.0
            hit = True

        if hit and kw not in matched_terms:
            matched_terms.append(kw)

    for phrase in intent.literal_phrases:
        if phrase in name_low or phrase in sub_low:
            score += 30.0
            primary_field_hit = True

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

    # 5. Guardrails against loose off-category bleed:
    # - Sensory queries without tag or primary-field hits are demoted.
    if intent.target_tags and not tag_hits and not primary_field_hit:
        score *= 0.25
    # - Nutrition modifier tags (e.g. "low-sugar") alone must never pull in off-category items.
    _nutrition_only_tags = {"low-sugar", "high-protein", "high-fibre", "low-sodium", "low-calorie"}
    sensory_tag_hits = [t for t in tag_hits if t not in _nutrition_only_tags]
    if intent.has_category_signal and product.category not in intent.categories:
        if not sensory_tag_hits and not primary_field_hit:
            return 0.0, []

    return min(100.0, round(score, 2)), reasons


async def search_by_craving(
    session: AsyncSession,
    query: str,
    *,
    market: str = "IN",
    category: str | None = None,
    sort_by: str = "score_desc",
    limit: int | None = None,
    offset: int = 0,
) -> CravingSearchResult:
    """Fast deterministic craving & adjective search across all Indian products."""
    intent = extract_craving_intent(query)

    stmt = select(Product).where(Product.market == market.upper())
    candidates = list((await session.scalars(stmt)).all())

    all_matches: list[RankedCravingMatch] = []
    for prod in candidates:
        relevance, reasons = score_product_relevance(prod, intent)
        if relevance < 16.0:
            continue

        rw_score = float(prod.rankwise_score) if prod.rankwise_score is not None else 40.0
        combined = round(relevance * 0.65 + rw_score * 0.35, 2)
        all_matches.append(
            RankedCravingMatch(
                product=prod,
                relevance_score=relevance,
                combined_score=combined,
                match_reasons=reasons,
            )
        )

    category_counts: dict[str, int] = {}
    for m in all_matches:
        cat = m.product.category
        category_counts[cat] = category_counts.get(cat, 0) + 1

    filtered = (
        [m for m in all_matches if m.product.category == category]
        if category
        else all_matches
    )

    if sort_by == "relevance":
        filtered.sort(
            key=lambda m: (
                -m.combined_score,
                -m.relevance_score,
                m.product.rankwise_score is None,
                -(float(m.product.rankwise_score) if m.product.rankwise_score is not None else 0.0),
                m.product.name.strip().lower(),
            )
        )
    else:
        filtered.sort(key=lambda m: _strict_product_sort_key(m.product, sort_by))

    total_matches = len(filtered)
    page = filtered[offset : offset + limit] if limit is not None else filtered[offset:]
    return CravingSearchResult(
        intent=intent,
        total_matches=total_matches,
        category_counts=category_counts,
        matches=page,
    )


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
        # Boost direct phrase matches in name or brand (word-bounded for short tokens)
        if _word_match(norm_q, prod.name.lower()) or _word_match(norm_q, prod.brand.lower()):
            relevance += 35.0
        if relevance >= 14.0:
            scored.append((relevance, prod))

    scored.sort(key=lambda item: _strict_product_sort_key(item[1], sort_by))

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
