"""Deterministic nutritional unit normalization and strict NULL safety.

Invariant:
    Missing nutritional fields MUST remain ``None`` (SQL NULL) and MUST NEVER
    be coerced to ``0.0``. Explicit ``0.0`` represents a declared zero.
"""

from dataclasses import dataclass, field
import re
from typing import Any, Literal

UnitBasis = Literal["100g", "100ml", "per_serving"]

CORE_NUTRIENT_FIELDS: tuple[str, ...] = (
    "calories_kcal",
    "total_carbs_g",
    "total_sugars_g",
    "added_sugars_g",
    "protein_g",
    "fibre_g",
    "total_fat_g",
    "saturated_fat_g",
    "trans_fat_g",
    "sodium_mg",
)

# Completeness weights: 85% across 10 core nutrients (8.5% each) + 15% ingredients list
_NUTRIENT_COMPLETENESS_WEIGHT = 0.085
_INGREDIENTS_COMPLETENESS_WEIGHT = 0.15


@dataclass(frozen=True, slots=True)
class RawNutritionInput:
    """Raw product nutritional label input prior to per-100g/100ml standardization."""

    basis: UnitBasis = "100g"
    serving_size_g_ml: float | None = None
    is_liquid: bool = False

    calories_kcal: float | None = None
    energy_kj: float | None = None
    total_carbs_g: float | None = None
    total_sugars_g: float | None = None
    added_sugars_g: float | None = None
    protein_g: float | None = None
    fibre_g: float | None = None
    total_fat_g: float | None = None
    saturated_fat_g: float | None = None
    trans_fat_g: float | None = None
    sodium_mg: float | None = None
    sodium_g: float | None = None
    salt_g: float | None = None

    ingredients_raw: str | None = None


@dataclass(frozen=True, slots=True)
class NormalizedNutrition:
    """Standardized per-100g or per-100ml nutrition record with NULL preservation."""

    nutrition_unit_basis: Literal["100g", "100ml"]
    serving_size_g_ml: float | None

    calories_kcal: float | None
    total_carbs_g: float | None
    total_sugars_g: float | None
    added_sugars_g: float | None
    protein_g: float | None
    fibre_g: float | None
    total_fat_g: float | None
    saturated_fat_g: float | None
    trans_fat_g: float | None
    sodium_mg: float | None

    completeness_score: float
    missing_nutrients: list[str] = field(default_factory=list)
    has_ingredients: bool = False
    conversion_notes: list[str] = field(default_factory=list)

    def to_nutrient_dict(self) -> dict[str, float | None]:
        """Return the 10 standardized nutrient fields preserving None."""
        return {name: getattr(self, name) for name in CORE_NUTRIENT_FIELDS}


def _scale_value(value: float | None, factor: float) -> float | None:
    """Scale a non-null nutrient value; preserve None strictly."""
    if value is None:
        return None
    return round(float(value) * factor, 2)


def _validate_non_negative(name: str, value: float | None) -> None:
    if value is not None and value < 0:
        raise ValueError(f"Nutrient '{name}' cannot be negative (got {value}).")


def normalize_nutrition(raw: RawNutritionInput) -> NormalizedNutrition:
    """Convert raw serving/label values to per-100g or per-100ml without coercing NULL to 0.

    Args:
        raw: Raw nutrition label declaration.

    Returns:
        NormalizedNutrition standardized to 100g or 100ml.

    Raises:
        ValueError: On invalid basis, non-positive serving size, negative nutrients,
            or physically contradictory macro/fat/sugar declarations.
    """
    notes: list[str] = []

    # Resolve energy_kj -> calories_kcal only when calories_kcal is missing
    calories_kcal = raw.calories_kcal
    if calories_kcal is None and raw.energy_kj is not None:
        _validate_non_negative("energy_kj", raw.energy_kj)
        calories_kcal = raw.energy_kj / 4.184
        notes.append("Converted energy_kj to calories_kcal using 1 kcal = 4.184 kJ.")

    # Resolve sodium_g or salt_g -> sodium_mg only when sodium_mg is missing
    sodium_mg = raw.sodium_mg
    if sodium_mg is None and raw.sodium_g is not None:
        _validate_non_negative("sodium_g", raw.sodium_g)
        sodium_mg = raw.sodium_g * 1000.0
        notes.append("Converted sodium_g to sodium_mg.")
    elif sodium_mg is None and raw.salt_g is not None:
        _validate_non_negative("salt_g", raw.salt_g)
        sodium_mg = (raw.salt_g / 2.5) * 1000.0
        notes.append("Converted salt_g to sodium_mg using Na = salt / 2.5.")

    raw_values: dict[str, float | None] = {
        "calories_kcal": calories_kcal,
        "total_carbs_g": raw.total_carbs_g,
        "total_sugars_g": raw.total_sugars_g,
        "added_sugars_g": raw.added_sugars_g,
        "protein_g": raw.protein_g,
        "fibre_g": raw.fibre_g,
        "total_fat_g": raw.total_fat_g,
        "saturated_fat_g": raw.saturated_fat_g,
        "trans_fat_g": raw.trans_fat_g,
        "sodium_mg": sodium_mg,
    }

    for field_name, val in raw_values.items():
        _validate_non_negative(field_name, val)

    # Determine scaling factor
    if raw.basis == "per_serving":
        if raw.serving_size_g_ml is None or raw.serving_size_g_ml <= 0:
            raise ValueError(
                "serving_size_g_ml must be provided and > 0 when basis is 'per_serving'."
            )
        scale = 100.0 / float(raw.serving_size_g_ml)
        target_basis: Literal["100g", "100ml"] = "100ml" if raw.is_liquid else "100g"
        notes.append(
            f"Scaled per-serving ({raw.serving_size_g_ml}{'ml' if raw.is_liquid else 'g'}) "
            f"to per-{target_basis} (factor={scale:.4f})."
        )
    elif raw.basis in ("100g", "100ml"):
        scale = 1.0
        target_basis = "100ml" if (raw.basis == "100ml" or raw.is_liquid) else "100g"
        if raw.serving_size_g_ml is not None and raw.serving_size_g_ml <= 0:
            raise ValueError("serving_size_g_ml must be > 0 when provided.")
    else:
        raise ValueError(f"Unsupported nutrition basis: {raw.basis}")

    scaled: dict[str, float | None] = {
        name: _scale_value(val, scale) for name, val in raw_values.items()
    }

    # Physical consistency checks (allowing 0.5g label-rounding tolerance)
    _tol = 0.5
    if (
        scaled["saturated_fat_g"] is not None
        and scaled["total_fat_g"] is not None
        and scaled["saturated_fat_g"] > scaled["total_fat_g"] + _tol
    ):
        raise ValueError(
            f"saturated_fat_g ({scaled['saturated_fat_g']}) cannot exceed "
            f"total_fat_g ({scaled['total_fat_g']})."
        )

    if (
        scaled["trans_fat_g"] is not None
        and scaled["total_fat_g"] is not None
        and scaled["trans_fat_g"] > scaled["total_fat_g"] + _tol
    ):
        raise ValueError(
            f"trans_fat_g ({scaled['trans_fat_g']}) cannot exceed "
            f"total_fat_g ({scaled['total_fat_g']})."
        )

    if (
        scaled["total_sugars_g"] is not None
        and scaled["total_carbs_g"] is not None
        and scaled["total_sugars_g"] > scaled["total_carbs_g"] + _tol
    ):
        raise ValueError(
            f"total_sugars_g ({scaled['total_sugars_g']}) cannot exceed "
            f"total_carbs_g ({scaled['total_carbs_g']})."
        )

    if (
        scaled["added_sugars_g"] is not None
        and scaled["total_sugars_g"] is not None
        and scaled["added_sugars_g"] > scaled["total_sugars_g"] + _tol
    ):
        raise ValueError(
            f"added_sugars_g ({scaled['added_sugars_g']}) cannot exceed "
            f"total_sugars_g ({scaled['total_sugars_g']})."
        )

    # Completeness calculation (NULL lowers completeness; 0.0 counts as present)
    missing_nutrients = [
        name for name in CORE_NUTRIENT_FIELDS if scaled[name] is None
    ]
    present_count = len(CORE_NUTRIENT_FIELDS) - len(missing_nutrients)
    has_ingredients = bool(raw.ingredients_raw and raw.ingredients_raw.strip())
    completeness = round(
        present_count * _NUTRIENT_COMPLETENESS_WEIGHT
        + (_INGREDIENTS_COMPLETENESS_WEIGHT if has_ingredients else 0.0),
        3,
    )

    return NormalizedNutrition(
        nutrition_unit_basis=target_basis,
        serving_size_g_ml=raw.serving_size_g_ml,
        calories_kcal=scaled["calories_kcal"],
        total_carbs_g=scaled["total_carbs_g"],
        total_sugars_g=scaled["total_sugars_g"],
        added_sugars_g=scaled["added_sugars_g"],
        protein_g=scaled["protein_g"],
        fibre_g=scaled["fibre_g"],
        total_fat_g=scaled["total_fat_g"],
        saturated_fat_g=scaled["saturated_fat_g"],
        trans_fat_g=scaled["trans_fat_g"],
        sodium_mg=scaled["sodium_mg"],
        completeness_score=min(1.0, completeness),
        missing_nutrients=missing_nutrients,
        has_ingredients=has_ingredients,
        conversion_notes=notes,
    )


def extract_search_tags(
    *,
    name: str,
    brand: str = "",
    category: str = "",
    subcategory: str | None = None,
    description: str | None = None,
    ingredients_raw: str | None = None,
    ingredient_flags: dict[str, Any] | None = None,
    calories_kcal: float | None = None,
    total_sugars_g: float | None = None,
    added_sugars_g: float | None = None,
    protein_g: float | None = None,
    fibre_g: float | None = None,
    sodium_mg: float | None = None,
) -> list[str]:
    """Deterministically compute indexed craving, sensory, and nutrition tags.

    Respects NULL != 0 strictly: nutritional tags are only emitted when values are known.
    """
    tags: set[str] = set()
    flags = ingredient_flags or {}
    text = " ".join(
        part for part in (name, brand, subcategory or "", description or "", ingredients_raw or "") if part
    ).lower()
    name_sub = f"{name} {subcategory or ''}".lower()

    # Include explicit texture/flavour flags if present
    for t in flags.get("textures", []) or []:
        tags.add(str(t).strip().lower())
    for f in flags.get("flavours", []) or []:
        tags.add(str(f).strip().lower())

    # Heat, spice & savoury meals ("hot", "spicy", "masala")
    # Exclude natural colorants ("paprika extract", "turmeric extract") and "marsala".
    _name_spice_re = re.compile(
        r"\b(?:spicy|masala|chill?i|jalapeno|schezwan|szechuan|"
        r"peri[\s-]*peri|achaar[i]?|tandoori|hot\s*(?:&|and|'n'?)\s*(?:sweet|sour|spicy)|"
        r"sizzlin\s*hot|flamin\s*hot|chatpata|teekha|tadka|chatka|"
        r"manchurian|tom\s*yum|bhujia|sev|namkeen)\b",
        re.IGNORECASE,
    )
    _ing_clean = re.sub(
        r"\b(?:paprika|turmeric|chilli)\s+extract\b|\bmarsala\b",
        "",
        (ingredients_raw or "").lower(),
    )
    _ing_spice_re = re.compile(
        r"\b(?:red\s+chill?i|green\s+chill?i|chill?i\s+powder|cayenne|jalapeno|"
        r"schezwan|szechuan|peri[\s-]*peri|garam\s+masala|masala)\b",
        re.IGNORECASE,
    )
    _warm_meal_re = re.compile(
        r"\b(?:noodles?|soup|soups|curry|pasta|ready\s*meal|maggi|maggie|yippee|ramen)\b",
        re.IGNORECASE,
    )
    _explicit_hot_name = bool(
        re.search(r"\bhot\b(?!\s*(?:chocolate|cocoa|fudge|caramel|milk|coffee))", name_sub)
    )
    if _name_spice_re.search(name_sub) or _explicit_hot_name:
        tags.update({"hot", "spicy", "savory"})
    elif category in ("chips_and_savoury", "instant_and_ready_to_eat") and _ing_spice_re.search(_ing_clean):
        tags.update({"hot", "spicy", "savory"})

    if re.search(r"\bmasala\b", name_sub) or (
        category in ("chips_and_savoury", "instant_and_ready_to_eat")
        and re.search(r"\bmasala\b", _ing_clean)
    ):
        tags.add("masala")
    if category == "instant_and_ready_to_eat" and _warm_meal_re.search(text):
        tags.update({"hot", "savory"})
        if re.search(r"\b(?:masala|chill?i|pepper|spicy)\b", name_sub) or _ing_spice_re.search(_ing_clean):
            tags.add("spicy")

    # Tangy / citrus / fruity
    if re.search(r"\b(?:tangy|achaar[i]?|lime|lemon|orange|citrus|mango|tomato|ketchup)\b", text):
        tags.add("tangy")
    if re.search(r"\b(?:mango|orange|fruit|berry|strawberry|pineapple|apple)\b", text):
        tags.add("fruity")

    # Chocolate & sweetness
    _choco_re = re.compile(r"\b(?:chocolate|chocolat|choco|cocoa|cacao|brownie|nutella)\b", re.IGNORECASE)
    if _choco_re.search(text) or "chocolate" in (subcategory or "").lower():
        tags.update({"chocolatey", "cocoa", "sweet"})
    if re.search(r"\bdark\b", name_sub) and _choco_re.search(text):
        tags.add("dark-chocolate")

    if (
        category in ("chocolate_and_confectionery", "ice_cream_and_frozen_desserts")
        or (total_sugars_g is not None and total_sugars_g >= 12.0)
    ):
        tags.add("sweet")

    # Textures: crunchy / crispy / creamy / smooth / cold / refreshing / fizzy
    if category in ("chips_and_savoury", "biscuits_and_cookies") or re.search(
        r"\b(?:crunchy|crispy|crisp|wafer|chips|muesli|granola|flakes|rusk|cracker|almond|peanuts?)\b",
        name_sub,
    ):
        tags.update({"crunchy", "crispy"})

    # Do NOT tag chocolates/noodles as "creamy" just because ingredients list "milk solids" or "cocoa butter"
    _creamy_re = re.compile(
        r"\b(?:creamy|cream|creme|icecream|mousse|ganache|kulfi|malai|yogurt|curd|dahi|milkshake|smoothie)\b",
        re.IGNORECASE,
    )
    if category in ("ice_cream_and_frozen_desserts", "dairy_and_spreads") or _creamy_re.search(name_sub):
        tags.update({"creamy", "smooth"})

    if category in ("ice_cream_and_frozen_desserts", "packaged_beverages") or re.search(
        r"\b(?:cold|iced|frozen|coconut\s*water|juice|soda|cola|refreshing|sorbet|kulfi)\b",
        name_sub,
    ):
        tags.update({"cold", "refreshing"})

    if re.search(r"\b(?:carbonated|soda|cola|fizzy)\b", name_sub):
        tags.update({"fizzy", "cold", "refreshing"})

    # Savoury, salty, cooking method, nuts, whole grains
    if category in ("chips_and_savoury", "instant_and_ready_to_eat") or re.search(
        r"\b(?:salted|savoury|savory|cheese|paneer)\b", name_sub
    ):
        tags.add("savory")
    if (sodium_mg is not None and sodium_mg >= 300.0) or re.search(r"\bsalted\b", name_sub):
        tags.add("salty")

    cooking_method = str(flags.get("cooking_method") or "").lower()
    if cooking_method in {"baked", "popped", "roasted"}:
        tags.add(cooking_method)
    if "baked" in name_sub:
        tags.add("baked")
    if "roasted" in name_sub:
        tags.add("roasted")
    if "popped" in name_sub:
        tags.add("popped")

    if flags.get("contains_nuts_or_seeds") or any(
        w in text for w in ("almond", "peanut", "cashew", "hazelnut", "pistachio", "walnut")
    ):
        tags.add("nutty")

    if flags.get("contains_whole_grain") or any(
        w in text for w in ("whole wheat", "atta", "oats", "ragi", "millet", "multigrain", "muesli")
    ):
        tags.add("whole-grain")

    # Nutritional descriptors (strict NULL safety)
    if protein_g is not None and protein_g >= 8.0:
        tags.add("high-protein")
    if fibre_g is not None and fibre_g >= 5.0:
        tags.add("high-fibre")
    if added_sugars_g is not None:
        if added_sugars_g == 0.0:
            tags.update({"no-added-sugar", "low-sugar"})
        elif added_sugars_g <= 5.0:
            tags.add("low-sugar")
    if calories_kcal is not None and calories_kcal <= 150.0:
        tags.add("low-calorie")
    if sodium_mg is not None and sodium_mg <= 120.0:
        tags.add("low-sodium")

    return sorted(tags)
