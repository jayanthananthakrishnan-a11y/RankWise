"""Deterministic, category-specific Rankwise Scoring Engine.

STRICT RULES:
    1. Zero LLM imports or non-deterministic randomness.
    2. Accepts ONLY standardized per-100g/100ml nutritional values + structured flags.
    3. Missing values (None / SQL NULL) are excluded from BOTH numerator and denominator
       of weighted nutrient scoring—never coerced to 0.0—and reduce completeness_score.
"""

from dataclasses import dataclass, field
from typing import Any, Literal

from app.services.normalizer import NormalizedNutrition

SCORING_VERSION = "1.1.0"

CanonicalCategory = Literal[
    "chocolate_and_confectionery",
    "biscuits_and_cookies",
    "chips_and_savoury",
    "ice_cream_and_frozen_desserts",
    "packaged_beverages",
    "breakfast_cereals_and_bars",
    "dairy_and_spreads",
    "instant_and_ready_to_eat",
]

CATEGORY_ALIASES: dict[str, CanonicalCategory] = {
    "chocolate_and_confectionery": "chocolate_and_confectionery",
    "chocolate": "chocolate_and_confectionery",
    "confectionery": "chocolate_and_confectionery",
    "chocolate_bars": "chocolate_and_confectionery",
    "biscuits_and_cookies": "biscuits_and_cookies",
    "biscuits": "biscuits_and_cookies",
    "cookies": "biscuits_and_cookies",
    "crackers": "biscuits_and_cookies",
    "rusks": "biscuits_and_cookies",
    "chips_and_savoury": "chips_and_savoury",
    "chips": "chips_and_savoury",
    "savoury": "chips_and_savoury",
    "savoury_snacks": "chips_and_savoury",
    "namkeen": "chips_and_savoury",
    "nuts_and_seeds": "chips_and_savoury",
    "ice_cream_and_frozen_desserts": "ice_cream_and_frozen_desserts",
    "ice_cream": "ice_cream_and_frozen_desserts",
    "frozen_desserts": "ice_cream_and_frozen_desserts",
    "frozen_dessert": "ice_cream_and_frozen_desserts",
    "packaged_beverages": "packaged_beverages",
    "beverages": "packaged_beverages",
    "drinks": "packaged_beverages",
    "fruit_juices": "packaged_beverages",
    "coconut_water": "packaged_beverages",
    "soft_drinks": "packaged_beverages",
    "breakfast_cereals_and_bars": "breakfast_cereals_and_bars",
    "breakfast_cereals": "breakfast_cereals_and_bars",
    "cereals": "breakfast_cereals_and_bars",
    "oats": "breakfast_cereals_and_bars",
    "muesli": "breakfast_cereals_and_bars",
    "granola_bars": "breakfast_cereals_and_bars",
    "protein_bars": "breakfast_cereals_and_bars",
    "dairy_and_spreads": "dairy_and_spreads",
    "dairy": "dairy_and_spreads",
    "spreads": "dairy_and_spreads",
    "peanut_butter": "dairy_and_spreads",
    "yogurt": "dairy_and_spreads",
    "instant_and_ready_to_eat": "instant_and_ready_to_eat",
    "ready_to_eat": "instant_and_ready_to_eat",
    "instant_noodles": "instant_and_ready_to_eat",
    "noodles": "instant_and_ready_to_eat",
    "sauces": "instant_and_ready_to_eat",
    "meals": "instant_and_ready_to_eat",
}


@dataclass(frozen=True, slots=True)
class NutrientRule:
    """Linear piecewise threshold rule for a single standardized nutrient."""

    field_name: str
    display_label: str
    direction: Literal["penalty", "reward"]
    weight: float
    best_value: float
    worst_value: float
    unit: str


@dataclass(frozen=True, slots=True)
class CategoryScoringProfile:
    """Versioned scoring profile for a food category."""

    category: CanonicalCategory
    display_name: str
    unit_basis: Literal["100g", "100ml"]
    description: str
    nutrient_rules: tuple[NutrientRule, ...]


CATEGORY_PROFILES: dict[CanonicalCategory, CategoryScoringProfile] = {
    "chocolate_and_confectionery": CategoryScoringProfile(
        category="chocolate_and_confectionery",
        display_name="Chocolate & Confectionery",
        unit_basis="100g",
        description=(
            "Evaluates chocolates and cocoa snacks on added sugar, total sugar, "
            "saturated and trans fats, while rewarding cocoa solids, nuts/seeds, "
            "protein, and dietary fibre."
        ),
        nutrient_rules=(
            NutrientRule("added_sugars_g", "Added Sugars", "penalty", 0.28, 0.0, 45.0, "g"),
            NutrientRule("total_sugars_g", "Total Sugars", "penalty", 0.12, 0.0, 55.0, "g"),
            NutrientRule("saturated_fat_g", "Saturated Fat", "penalty", 0.16, 0.0, 22.0, "g"),
            NutrientRule("trans_fat_g", "Trans Fat", "penalty", 0.14, 0.0, 1.0, "g"),
            NutrientRule("protein_g", "Protein", "reward", 0.14, 12.0, 0.0, "g"),
            NutrientRule("fibre_g", "Dietary Fibre", "reward", 0.16, 10.0, 0.0, "g"),
        ),
    ),
    "biscuits_and_cookies": CategoryScoringProfile(
        category="biscuits_and_cookies",
        display_name="Biscuits & Cookies",
        unit_basis="100g",
        description=(
            "Evaluates biscuits and cookies on added sugar, saturated fat, trans fat, "
            "and sodium, while rewarding whole grains, dietary fibre, and protein."
        ),
        nutrient_rules=(
            NutrientRule("added_sugars_g", "Added Sugars", "penalty", 0.25, 0.0, 30.0, "g"),
            NutrientRule("total_sugars_g", "Total Sugars", "penalty", 0.08, 0.0, 35.0, "g"),
            NutrientRule("saturated_fat_g", "Saturated Fat", "penalty", 0.18, 0.0, 16.0, "g"),
            NutrientRule("trans_fat_g", "Trans Fat", "penalty", 0.12, 0.0, 1.0, "g"),
            NutrientRule("sodium_mg", "Sodium", "penalty", 0.10, 0.0, 650.0, "mg"),
            NutrientRule("fibre_g", "Dietary Fibre", "reward", 0.15, 8.0, 0.0, "g"),
            NutrientRule("protein_g", "Protein", "reward", 0.12, 12.0, 0.0, "g"),
        ),
    ),
    "chips_and_savoury": CategoryScoringProfile(
        category="chips_and_savoury",
        display_name="Chips & Savoury Snacks",
        unit_basis="100g",
        description=(
            "Evaluates chips and savoury snacks primarily on sodium, saturated fat, "
            "trans fat, total fat, and cooking oil profile, while rewarding fibre and protein."
        ),
        nutrient_rules=(
            NutrientRule("sodium_mg", "Sodium", "penalty", 0.28, 0.0, 950.0, "mg"),
            NutrientRule("saturated_fat_g", "Saturated Fat", "penalty", 0.20, 0.0, 18.0, "g"),
            NutrientRule("trans_fat_g", "Trans Fat", "penalty", 0.14, 0.0, 1.0, "g"),
            NutrientRule("total_fat_g", "Total Fat", "penalty", 0.14, 5.0, 40.0, "g"),
            NutrientRule("fibre_g", "Dietary Fibre", "reward", 0.12, 8.0, 0.0, "g"),
            NutrientRule("protein_g", "Protein", "reward", 0.12, 14.0, 0.0, "g"),
        ),
    ),
    "ice_cream_and_frozen_desserts": CategoryScoringProfile(
        category="ice_cream_and_frozen_desserts",
        display_name="Ice Cream & Frozen Desserts",
        unit_basis="100g",
        description=(
            "Evaluates ice creams and frozen desserts on added sugar, energy density, "
            "saturated fat, trans fat, protein, and dairy milk-fat vs vegetable-fat formulation."
        ),
        nutrient_rules=(
            NutrientRule("added_sugars_g", "Added Sugars", "penalty", 0.26, 0.0, 26.0, "g"),
            NutrientRule("total_sugars_g", "Total Sugars", "penalty", 0.08, 0.0, 32.0, "g"),
            NutrientRule("calories_kcal", "Calories", "penalty", 0.18, 60.0, 300.0, "kcal"),
            NutrientRule("saturated_fat_g", "Saturated Fat", "penalty", 0.18, 0.0, 15.0, "g"),
            NutrientRule("trans_fat_g", "Trans Fat", "penalty", 0.10, 0.0, 0.8, "g"),
            NutrientRule("protein_g", "Protein", "reward", 0.20, 8.0, 0.0, "g"),
        ),
    ),
    "packaged_beverages": CategoryScoringProfile(
        category="packaged_beverages",
        display_name="Packaged Beverages",
        unit_basis="100ml",
        description=(
            "Evaluates packaged drinks per 100ml with heavy weighting on added sugar, "
            "total sugar, and liquid calories, rewarding natural coconut water / 100% "
            "fruit formulations and zero added sugar."
        ),
        nutrient_rules=(
            NutrientRule("added_sugars_g", "Added Sugars", "penalty", 0.36, 0.0, 12.0, "g"),
            NutrientRule("total_sugars_g", "Total Sugars", "penalty", 0.22, 0.0, 14.0, "g"),
            NutrientRule("calories_kcal", "Calories", "penalty", 0.20, 0.0, 65.0, "kcal"),
            NutrientRule("sodium_mg", "Sodium", "penalty", 0.10, 0.0, 150.0, "mg"),
            NutrientRule("fibre_g", "Dietary Fibre", "reward", 0.12, 2.5, 0.0, "g"),
        ),
    ),
    "breakfast_cereals_and_bars": CategoryScoringProfile(
        category="breakfast_cereals_and_bars",
        display_name="Breakfast Cereals & Bars",
        unit_basis="100g",
        description=(
            "Evaluates muesli, oats, cornflakes, granola bars, and protein bars on "
            "added sugar, saturated/trans fats, and sodium, while rewarding whole grains, "
            "dietary fibre, and protein."
        ),
        nutrient_rules=(
            NutrientRule("added_sugars_g", "Added Sugars", "penalty", 0.24, 0.0, 32.0, "g"),
            NutrientRule("total_sugars_g", "Total Sugars", "penalty", 0.08, 0.0, 38.0, "g"),
            NutrientRule("saturated_fat_g", "Saturated Fat", "penalty", 0.12, 0.0, 12.0, "g"),
            NutrientRule("trans_fat_g", "Trans Fat", "penalty", 0.10, 0.0, 0.8, "g"),
            NutrientRule("sodium_mg", "Sodium", "penalty", 0.10, 0.0, 600.0, "mg"),
            NutrientRule("fibre_g", "Dietary Fibre", "reward", 0.18, 10.0, 0.0, "g"),
            NutrientRule("protein_g", "Protein", "reward", 0.18, 20.0, 0.0, "g"),
        ),
    ),
    "dairy_and_spreads": CategoryScoringProfile(
        category="dairy_and_spreads",
        display_name="Dairy & Spreads",
        unit_basis="100g",
        description=(
            "Evaluates yogurts, paneer, cheese, nut butters, chocolate spreads, and jams "
            "on added sugars, saturated/trans fats, and sodium, while rewarding protein and fibre."
        ),
        nutrient_rules=(
            NutrientRule("added_sugars_g", "Added Sugars", "penalty", 0.24, 0.0, 35.0, "g"),
            NutrientRule("total_sugars_g", "Total Sugars", "penalty", 0.08, 0.0, 45.0, "g"),
            NutrientRule("saturated_fat_g", "Saturated Fat", "penalty", 0.16, 0.0, 18.0, "g"),
            NutrientRule("trans_fat_g", "Trans Fat", "penalty", 0.12, 0.0, 1.0, "g"),
            NutrientRule("sodium_mg", "Sodium", "penalty", 0.12, 0.0, 800.0, "mg"),
            NutrientRule("protein_g", "Protein", "reward", 0.20, 22.0, 0.0, "g"),
            NutrientRule("fibre_g", "Dietary Fibre", "reward", 0.08, 8.0, 0.0, "g"),
        ),
    ),
    "instant_and_ready_to_eat": CategoryScoringProfile(
        category="instant_and_ready_to_eat",
        display_name="Instant & Ready-to-Eat",
        unit_basis="100g",
        description=(
            "Evaluates instant noodles, pasta, ready meals, soups, and sauces/ketchups "
            "with strong emphasis on sodium, saturated/trans fats, and added sugars, "
            "while rewarding fibre and protein."
        ),
        nutrient_rules=(
            NutrientRule("sodium_mg", "Sodium", "penalty", 0.30, 0.0, 1400.0, "mg"),
            NutrientRule("saturated_fat_g", "Saturated Fat", "penalty", 0.18, 0.0, 14.0, "g"),
            NutrientRule("trans_fat_g", "Trans Fat", "penalty", 0.12, 0.0, 1.0, "g"),
            NutrientRule("added_sugars_g", "Added Sugars", "penalty", 0.12, 0.0, 20.0, "g"),
            NutrientRule("fibre_g", "Dietary Fibre", "reward", 0.14, 7.0, 0.0, "g"),
            NutrientRule("protein_g", "Protein", "reward", 0.14, 14.0, 0.0, "g"),
        ),
    ),
}


@dataclass(frozen=True, slots=True)
class ScoreResult:
    """Full deterministic Rankwise Score output with explainable breakdown."""

    rankwise_score: float | None
    is_scoreable: bool
    category: CanonicalCategory
    scoring_version: str
    completeness_score: float
    confidence_tier: Literal["high", "medium", "low"]
    base_nutrient_score: float | None
    ingredient_modifier_total: float
    component_scores: dict[str, dict[str, Any]]
    ingredient_modifiers: list[dict[str, Any]]
    strengths: list[str]
    weaknesses: list[str]
    missing_data_notes: list[str] = field(default_factory=list)

    def to_breakdown_dict(self) -> dict[str, Any]:
        """Serialize score breakdown for PostgreSQL JSONB persistence & API responses."""
        return {
            "rankwise_score": self.rankwise_score,
            "is_scoreable": self.is_scoreable,
            "category": self.category,
            "scoring_version": self.scoring_version,
            "completeness_score": self.completeness_score,
            "confidence_tier": self.confidence_tier,
            "base_nutrient_score": self.base_nutrient_score,
            "ingredient_modifier_total": self.ingredient_modifier_total,
            "component_scores": self.component_scores,
            "ingredient_modifiers": self.ingredient_modifiers,
            "strengths": self.strengths,
            "weaknesses": self.weaknesses,
            "missing_data_notes": self.missing_data_notes,
        }


def resolve_category(category: str) -> CanonicalCategory:
    """Resolve user/API category string or alias to a canonical scoring category."""
    key = category.strip().lower().replace("-", "_").replace(" ", "_")
    if key not in CATEGORY_ALIASES:
        supported = ", ".join(sorted(CATEGORY_PROFILES.keys()))
        raise ValueError(
            f"Unsupported category '{category}'. Supported categories: {supported}"
        )
    return CATEGORY_ALIASES[key]


def _score_rule(value: float, rule: NutrientRule) -> float:
    """Compute bounded [0.0, 100.0] subscore for a known nutrient value."""
    if rule.direction == "penalty":
        # Lower is better: value <= best -> 100, value >= worst -> 0
        if value <= rule.best_value:
            return 100.0
        if value >= rule.worst_value:
            return 0.0
        ratio = (value - rule.best_value) / (rule.worst_value - rule.best_value)
        return round((1.0 - ratio) * 100.0, 2)
    else:
        # Reward: higher is better: value >= best -> 100, value <= worst -> 0
        if value >= rule.best_value:
            return 100.0
        if value <= rule.worst_value:
            return 0.0
        ratio = (value - rule.worst_value) / (rule.best_value - rule.worst_value)
        return round(ratio * 100.0, 2)


def _evaluate_ingredient_modifiers(
    category: CanonicalCategory,
    nutrition: NormalizedNutrition,
    flags: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Apply transparent, evidence-aligned ingredient modifiers within [-15, +15]."""
    modifiers: list[dict[str, Any]] = []
    strengths: list[str] = []
    weaknesses: list[str] = []

    def add_mod(key: str, delta: float, reason: str) -> None:
        modifiers.append({"key": key, "delta": delta, "reason": reason})
        if delta > 0:
            strengths.append(reason)
        elif delta < 0:
            weaknesses.append(reason)

    # Universal industrial trans / hydrogenated oil flag
    if flags.get("contains_hydrogenated_fat"):
        add_mod(
            "hydrogenated_fat",
            -10.0,
            "Contains partially hydrogenated or hydrogenated vegetable fats.",
        )

    if flags.get("contains_artificial_colours_or_flavours"):
        add_mod(
            "artificial_colours_or_flavours",
            -2.0,
            "Contains artificial colours or synthetic flavouring agents.",
        )

    if category == "chocolate_and_confectionery":
        cocoa_pct = flags.get("cocoa_solids_pct")
        if isinstance(cocoa_pct, (int, float)):
            if cocoa_pct >= 70:
                add_mod(
                    "high_cocoa_solids",
                    8.0,
                    f"High cocoa solids content ({cocoa_pct:.0f}%), providing polyphenols with lower sugar density.",
                )
            elif cocoa_pct >= 50:
                add_mod(
                    "moderate_cocoa_solids",
                    4.0,
                    f"Moderate cocoa solids content ({cocoa_pct:.0f}%).",
                )
        if flags.get("contains_nuts_or_seeds"):
            add_mod(
                "nuts_or_seeds",
                4.0,
                "Includes whole nuts or seeds contributing unsaturated fats and micronutrients.",
            )

    elif category == "biscuits_and_cookies":
        if flags.get("contains_whole_grain"):
            add_mod(
                "whole_grain",
                6.0,
                "Uses whole grain flour (e.g., whole wheat, oats, or millets).",
            )
        elif flags.get("refined_flour_primary"):
            add_mod(
                "refined_flour_primary",
                -5.0,
                "Refined wheat flour (maida) is the primary base without whole grains.",
            )
        if flags.get("oil_type") == "palm":
            add_mod(
                "palm_oil_base",
                -2.0,
                "Uses refined palm oil (higher saturated palmitic fat fraction; distinct from trans fat).",
            )

    elif category == "chips_and_savoury":
        cooking_method = str(flags.get("cooking_method") or "").lower()
        if cooking_method in {"baked", "popped", "roasted"}:
            add_mod(
                "cooking_method",
                4.0,
                f"Prepared via {cooking_method} processing rather than deep-frying.",
            )
        oil_type = str(flags.get("oil_type") or "").lower()
        if oil_type in {"sunflower", "high_oleic_sunflower", "olive", "rice_bran"}:
            add_mod(
                "unsaturated_cooking_oil",
                3.0,
                f"Prepared with {oil_type.replace('_', ' ')} oil (predominantly unsaturated fats).",
            )
        elif oil_type == "palm":
            add_mod(
                "palm_oil_frying",
                -2.0,
                "Fried in palm oil (higher saturated fat ratio than sunflower/rice bran oil; not equivalent to trans fat).",
            )

    elif category == "ice_cream_and_frozen_desserts":
        if flags.get("is_dairy_ice_cream"):
            add_mod(
                "dairy_ice_cream",
                5.0,
                "Formulated with real dairy milk/cream rather than vegetable oil substitutes.",
            )
        elif flags.get("is_vegetable_fat_frozen_dessert"):
            add_mod(
                "vegetable_fat_frozen_dessert",
                -6.0,
                "Frozen dessert using edible vegetable oil instead of dairy milk fat.",
            )

    elif category == "packaged_beverages":
        if flags.get("is_100pct_fruit_or_coconut_water") and nutrition.added_sugars_g == 0.0:
            add_mod(
                "natural_unsweetened_beverage",
                10.0,
                "100% coconut water or pure fruit formulation with verified zero added sugar.",
            )
        if flags.get("contains_artificial_sweeteners"):
            add_mod(
                "artificial_sweeteners",
                -6.0,
                "Contains non-sugar artificial sweeteners.",
            )
        if flags.get("contains_preservatives"):
            add_mod(
                "preservatives",
                -2.0,
                "Contains added chemical preservatives.",
            )

    elif category == "breakfast_cereals_and_bars":
        if flags.get("contains_whole_grain"):
            add_mod(
                "whole_grain",
                6.0,
                "Whole grains (oats, whole wheat, or millets) form a primary base.",
            )
        elif flags.get("refined_flour_primary"):
            add_mod(
                "refined_flour_primary",
                -4.0,
                "Refined grain flour/starch dominates over whole grains.",
            )
        if flags.get("contains_nuts_or_seeds"):
            add_mod(
                "nuts_or_seeds",
                4.0,
                "Includes nuts or seeds contributing unsaturated fats and micronutrients.",
            )

    elif category == "dairy_and_spreads":
        if flags.get("contains_nuts_or_seeds"):
            add_mod(
                "nuts_or_seeds",
                4.0,
                "Nut/seed-based formulation providing unsaturated fats and plant protein.",
            )
        if flags.get("oil_type") == "palm":
            add_mod(
                "palm_oil_base",
                -3.0,
                "Contains added palm oil (higher saturated fat fraction than natural nut oils).",
            )

    elif category == "instant_and_ready_to_eat":
        if flags.get("contains_whole_grain"):
            add_mod(
                "whole_grain",
                5.0,
                "Incorporates whole grains or millets instead of purely refined flour.",
            )
        elif flags.get("refined_flour_primary"):
            add_mod(
                "refined_flour_primary",
                -4.0,
                "Refined wheat flour (maida) is the primary base.",
            )
        if flags.get("oil_type") == "palm":
            add_mod(
                "palm_oil_base",
                -3.0,
                "Uses refined palm oil (higher saturated fat ratio).",
            )
        if flags.get("contains_preservatives"):
            add_mod(
                "preservatives",
                -2.0,
                "Contains added preservatives.",
            )

    return modifiers, strengths, weaknesses


def calculate_rankwise_score(
    nutrition: NormalizedNutrition,
    category: str,
    ingredient_flags: dict[str, Any] | None = None,
) -> ScoreResult:
    """Compute the deterministic Rankwise Score (0–100) for a normalized product.

    Missing nutrient fields (``None``) are excluded from both numerator and denominator
    so missing data is never treated as 0. At least 3 category-profile nutrients must
    be known for a product to be scoreable.
    """
    canonical_cat = resolve_category(category)
    profile = CATEGORY_PROFILES[canonical_cat]
    flags = ingredient_flags or {}

    component_scores: dict[str, dict[str, Any]] = {}
    strengths: list[str] = []
    weaknesses: list[str] = []
    missing_notes: list[str] = []

    weighted_sum = 0.0
    active_weight_sum = 0.0
    present_rule_count = 0

    for rule in profile.nutrient_rules:
        val: float | None = getattr(nutrition, rule.field_name)
        if val is None:
            component_scores[rule.field_name] = {
                "label": rule.display_label,
                "value": None,
                "unit": rule.unit,
                "direction": rule.direction,
                "weight": rule.weight,
                "subscore": None,
                "status": "missing_excluded",
            }
            missing_notes.append(
                f"{rule.display_label} is not declared (excluded from weighting, not treated as 0)."
            )
            continue

        present_rule_count += 1
        subscore = _score_rule(val, rule)
        weighted_sum += subscore * rule.weight
        active_weight_sum += rule.weight

        component_scores[rule.field_name] = {
            "label": rule.display_label,
            "value": val,
            "unit": rule.unit,
            "direction": rule.direction,
            "weight": rule.weight,
            "subscore": subscore,
            "status": "evaluated",
        }

        if subscore >= 75.0:
            strengths.append(
                f"Favourable {rule.display_label.lower()} ({val:g}{rule.unit} per {nutrition.nutrition_unit_basis})."
            )
        elif subscore <= 35.0:
            weaknesses.append(
                f"{'High' if rule.direction == 'penalty' else 'Low'} {rule.display_label.lower()} ({val:g}{rule.unit} per {nutrition.nutrition_unit_basis})."
            )

    if nutrition.completeness_score >= 0.8:
        confidence_tier: Literal["high", "medium", "low"] = "high"
    elif nutrition.completeness_score >= 0.5:
        confidence_tier = "medium"
    else:
        confidence_tier = "low"

    modifiers, mod_strengths, mod_weaknesses = _evaluate_ingredient_modifiers(
        canonical_cat, nutrition, flags
    )
    strengths.extend(mod_strengths)
    weaknesses.extend(mod_weaknesses)

    raw_mod_total = sum(float(m["delta"]) for m in modifiers)
    clamped_mod_total = max(-15.0, min(15.0, raw_mod_total))

    # Require at least 3 evaluated category nutrients to avoid misleading scores
    if present_rule_count < 3 or active_weight_sum <= 0.0:
        return ScoreResult(
            rankwise_score=None,
            is_scoreable=False,
            category=canonical_cat,
            scoring_version=SCORING_VERSION,
            completeness_score=nutrition.completeness_score,
            confidence_tier=confidence_tier,
            base_nutrient_score=None,
            ingredient_modifier_total=clamped_mod_total,
            component_scores=component_scores,
            ingredient_modifiers=modifiers,
            strengths=strengths,
            weaknesses=weaknesses,
            missing_data_notes=[
                "Insufficient nutritional data (<3 category parameters declared) to compute a reliable Rankwise Score.",
                *missing_notes,
            ],
        )

    base_score = round(weighted_sum / active_weight_sum, 2)
    final_score = round(max(0.0, min(100.0, base_score + clamped_mod_total)), 1)

    return ScoreResult(
        rankwise_score=final_score,
        is_scoreable=True,
        category=canonical_cat,
        scoring_version=SCORING_VERSION,
        completeness_score=nutrition.completeness_score,
        confidence_tier=confidence_tier,
        base_nutrient_score=base_score,
        ingredient_modifier_total=round(clamped_mod_total, 2),
        component_scores=component_scores,
        ingredient_modifiers=modifiers,
        strengths=strengths,
        weaknesses=weaknesses,
        missing_data_notes=missing_notes,
    )
