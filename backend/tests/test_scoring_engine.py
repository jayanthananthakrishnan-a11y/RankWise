"""Deterministic regression tests for Rankwise Scoring Engine across all 5 categories."""

import ast
from pathlib import Path

import pytest

from app.services.normalizer import RawNutritionInput, normalize_nutrition
from app.services.scoring_engine import (
    CATEGORY_PROFILES,
    SCORING_VERSION,
    calculate_rankwise_score,
    resolve_category,
)


def test_scoring_engine_has_zero_llm_imports() -> None:
    forbidden = {"llm_adapter", "httpx", "openai", "google", "anthropic", "rag_service"}
    for module_name in ("normalizer.py", "scoring_engine.py"):
        src_path = Path(__file__).resolve().parents[1] / "app" / "services" / module_name
        tree = ast.parse(src_path.read_text(encoding="utf-8"))
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
        for mod in imported:
            assert not any(bad in mod for bad in forbidden), (
                f"Deterministic module {module_name} must not import {mod}"
            )
    assert len(CATEGORY_PROFILES) == 8


def test_category_aliases_resolve_cleanly() -> None:
    assert resolve_category("chocolate") == "chocolate_and_confectionery"
    assert resolve_category("Biscuits") == "biscuits_and_cookies"
    assert resolve_category("chips") == "chips_and_savoury"
    assert resolve_category("ice_cream") == "ice_cream_and_frozen_desserts"
    assert resolve_category("drinks") == "packaged_beverages"

    with pytest.raises(ValueError, match="Unsupported category"):
        resolve_category("pet_food")


def test_chocolate_ranking_dark_nut_vs_sugary_bar() -> None:
    dark_chocolate = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=560.0,
            total_carbs_g=32.0,
            total_sugars_g=22.0,
            added_sugars_g=20.0,
            protein_g=9.5,
            fibre_g=10.5,
            total_fat_g=40.0,
            saturated_fat_g=18.0,
            trans_fat_g=0.0,
            sodium_mg=25.0,
            ingredients_raw="Cocoa Mass (70%), Almonds, Cane Sugar, Cocoa Butter",
        )
    )
    sugary_bar = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=530.0,
            total_carbs_g=64.0,
            total_sugars_g=52.0,
            added_sugars_g=48.0,
            protein_g=4.0,
            fibre_g=1.5,
            total_fat_g=28.0,
            saturated_fat_g=19.0,
            trans_fat_g=0.4,
            sodium_mg=140.0,
            ingredients_raw="Sugar, Hydrogenated Vegetable Fat, Milk Solids, Cocoa Solids",
        )
    )

    dark_score = calculate_rankwise_score(
        dark_chocolate,
        "chocolate",
        {"cocoa_solids_pct": 70, "contains_nuts_or_seeds": True},
    )
    bar_score = calculate_rankwise_score(
        sugary_bar,
        "chocolate",
        {"contains_hydrogenated_fat": True, "contains_artificial_colours_or_flavours": True},
    )

    assert dark_score.is_scoreable and bar_score.is_scoreable
    assert dark_score.rankwise_score is not None and bar_score.rankwise_score is not None
    assert dark_score.rankwise_score > bar_score.rankwise_score + 25.0
    assert dark_score.scoring_version == SCORING_VERSION


def test_biscuits_whole_grain_vs_refined_sugary() -> None:
    oats_digestive = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=445.0,
            total_carbs_g=62.0,
            total_sugars_g=12.0,
            added_sugars_g=10.0,
            protein_g=9.0,
            fibre_g=7.5,
            total_fat_g=16.0,
            saturated_fat_g=5.0,
            trans_fat_g=0.0,
            sodium_mg=280.0,
            ingredients_raw="Whole Wheat Flour, Rolled Oats, Sunflower Oil, Sugar",
        )
    )
    cream_biscuit = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=495.0,
            total_carbs_g=70.0,
            total_sugars_g=34.0,
            added_sugars_g=31.0,
            protein_g=4.5,
            fibre_g=1.2,
            total_fat_g=21.0,
            saturated_fat_g=11.0,
            trans_fat_g=0.2,
            sodium_mg=390.0,
            ingredients_raw="Refined Wheat Flour (Maida), Sugar, Palm Oil, Artificial Flavour",
        )
    )

    s_oats = calculate_rankwise_score(
        oats_digestive, "biscuits", {"contains_whole_grain": True}
    )
    s_cream = calculate_rankwise_score(
        cream_biscuit,
        "biscuits",
        {"refined_flour_primary": True, "oil_type": "palm"},
    )

    assert s_oats.rankwise_score is not None and s_cream.rankwise_score is not None
    assert s_oats.rankwise_score > s_cream.rankwise_score + 20.0


def test_chips_baked_sunflower_vs_high_sodium_fried() -> None:
    baked_chips = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=410.0,
            total_carbs_g=72.0,
            total_sugars_g=3.0,
            added_sugars_g=1.5,
            protein_g=7.5,
            fibre_g=5.0,
            total_fat_g=9.5,
            saturated_fat_g=1.5,
            trans_fat_g=0.0,
            sodium_mg=360.0,
            ingredients_raw="Potatoes, High Oleic Sunflower Oil, Sea Salt",
        )
    )
    fried_chips = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=545.0,
            total_carbs_g=51.0,
            total_sugars_g=2.5,
            added_sugars_g=1.5,
            protein_g=6.0,
            fibre_g=3.0,
            total_fat_g=35.0,
            saturated_fat_g=15.0,
            trans_fat_g=0.3,
            sodium_mg=880.0,
            ingredients_raw="Potatoes, Palmolein Oil, Salt, Artificial Flavour",
        )
    )

    s_baked = calculate_rankwise_score(
        baked_chips, "chips", {"cooking_method": "baked", "oil_type": "sunflower"}
    )
    s_fried = calculate_rankwise_score(
        fried_chips,
        "chips",
        {"oil_type": "palm", "contains_artificial_colours_or_flavours": True},
    )

    assert s_baked.rankwise_score is not None and s_fried.rankwise_score is not None
    assert s_baked.rankwise_score > s_fried.rankwise_score + 25.0


def test_ice_cream_vs_vegetable_fat_frozen_dessert() -> None:
    real_ice_cream = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=185.0,
            total_carbs_g=20.0,
            total_sugars_g=16.0,
            added_sugars_g=11.0,
            protein_g=5.5,
            fibre_g=0.5,
            total_fat_g=9.0,
            saturated_fat_g=5.5,
            trans_fat_g=0.0,
            sodium_mg=60.0,
            ingredients_raw="Milk, Cream, Sugar, Vanilla Extract",
        )
    )
    frozen_dessert = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=230.0,
            total_carbs_g=27.0,
            total_sugars_g=24.0,
            added_sugars_g=22.0,
            protein_g=2.0,
            fibre_g=0.0,
            total_fat_g=12.0,
            saturated_fat_g=10.5,
            trans_fat_g=0.2,
            sodium_mg=75.0,
            ingredients_raw="Water, Sugar, Edible Vegetable Oil, Liquid Glucose, Artificial Flavour",
        )
    )

    s_dairy = calculate_rankwise_score(
        real_ice_cream, "ice_cream", {"is_dairy_ice_cream": True}
    )
    s_veg = calculate_rankwise_score(
        frozen_dessert,
        "frozen_desserts",
        {
            "is_vegetable_fat_frozen_dessert": True,
            "contains_artificial_colours_or_flavours": True,
        },
    )

    assert s_dairy.rankwise_score is not None and s_veg.rankwise_score is not None
    assert s_dairy.rankwise_score > s_veg.rankwise_score + 20.0


def test_beverages_coconut_water_vs_cola() -> None:
    coconut_water = normalize_nutrition(
        RawNutritionInput(
            basis="100ml",
            is_liquid=True,
            calories_kcal=20.0,
            total_carbs_g=4.8,
            total_sugars_g=4.2,
            added_sugars_g=0.0,
            protein_g=0.2,
            fibre_g=0.0,
            total_fat_g=0.0,
            saturated_fat_g=0.0,
            trans_fat_g=0.0,
            sodium_mg=35.0,
            ingredients_raw="100% Tender Coconut Water",
        )
    )
    cola = normalize_nutrition(
        RawNutritionInput(
            basis="100ml",
            is_liquid=True,
            calories_kcal=44.0,
            total_carbs_g=10.8,
            total_sugars_g=10.8,
            added_sugars_g=10.8,
            protein_g=0.0,
            fibre_g=0.0,
            total_fat_g=0.0,
            saturated_fat_g=0.0,
            trans_fat_g=0.0,
            sodium_mg=12.0,
            ingredients_raw="Carbonated Water, Sugar, Colour (150d), Phosphoric Acid",
        )
    )

    s_coco = calculate_rankwise_score(
        coconut_water, "beverages", {"is_100pct_fruit_or_coconut_water": True}
    )
    s_cola = calculate_rankwise_score(
        cola, "beverages", {"contains_artificial_colours_or_flavours": True}
    )

    assert s_coco.rankwise_score is not None and s_cola.rankwise_score is not None
    assert s_coco.rankwise_score > s_cola.rankwise_score + 40.0


def test_missing_nutrient_excluded_not_treated_as_zero() -> None:
    with_null_added_sugar = normalize_nutrition(
        RawNutritionInput(
            basis="100ml",
            is_liquid=True,
            calories_kcal=45.0,
            total_sugars_g=11.0,
            added_sugars_g=None,  # Missing!
            sodium_mg=15.0,
            fibre_g=0.0,
        )
    )
    with_zero_added_sugar = normalize_nutrition(
        RawNutritionInput(
            basis="100ml",
            is_liquid=True,
            calories_kcal=45.0,
            total_sugars_g=11.0,
            added_sugars_g=0.0,  # Explicit zero
            sodium_mg=15.0,
            fibre_g=0.0,
        )
    )

    res_null = calculate_rankwise_score(with_null_added_sugar, "beverages")
    res_zero = calculate_rankwise_score(with_zero_added_sugar, "beverages")

    assert res_null.component_scores["added_sugars_g"]["status"] == "missing_excluded"
    assert res_null.component_scores["added_sugars_g"]["subscore"] is None
    assert res_zero.component_scores["added_sugars_g"]["status"] == "evaluated"
    assert res_zero.component_scores["added_sugars_g"]["subscore"] == 100.0
    assert res_null.rankwise_score != res_zero.rankwise_score
    assert res_null.completeness_score < res_zero.completeness_score


def test_insufficient_data_marks_product_unscoreable() -> None:
    sparse = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=500.0,
            total_carbs_g=60.0,
        )
    )
    res = calculate_rankwise_score(sparse, "chips")
    assert res.is_scoreable is False
    assert res.rankwise_score is None
    assert res.confidence_tier == "low"


def test_breakfast_cereals_and_bars_scoring() -> None:
    oats_muesli = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=385.0,
            total_carbs_g=64.0,
            total_sugars_g=9.0,
            added_sugars_g=5.0,
            protein_g=13.5,
            fibre_g=9.5,
            total_fat_g=8.0,
            saturated_fat_g=1.4,
            trans_fat_g=0.0,
            sodium_mg=60.0,
            ingredients_raw="Rolled Oats, Whole Wheat, Almonds, Honey",
        )
    )
    sugary_flakes = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=380.0,
            total_carbs_g=84.0,
            total_sugars_g=32.0,
            added_sugars_g=30.0,
            protein_g=5.5,
            fibre_g=2.0,
            total_fat_g=1.5,
            saturated_fat_g=0.4,
            trans_fat_g=0.0,
            sodium_mg=520.0,
            ingredients_raw="Refined Corn Flour, Sugar, Malt Extract, Salt",
        )
    )
    s_muesli = calculate_rankwise_score(
        oats_muesli,
        "breakfast_cereals_and_bars",
        {"contains_whole_grain": True, "contains_nuts_or_seeds": True},
    )
    s_flakes = calculate_rankwise_score(
        sugary_flakes,
        "breakfast_cereals",
        {"refined_flour_primary": True},
    )
    assert s_muesli.rankwise_score is not None and s_flakes.rankwise_score is not None
    assert s_muesli.rankwise_score > s_flakes.rankwise_score + 25.0


def test_dairy_and_spreads_scoring() -> None:
    natural_pb = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=615.0,
            total_carbs_g=16.0,
            total_sugars_g=4.0,
            added_sugars_g=0.0,
            protein_g=28.0,
            fibre_g=8.0,
            total_fat_g=49.0,
            saturated_fat_g=7.0,
            trans_fat_g=0.0,
            sodium_mg=15.0,
            ingredients_raw="100% Roasted Peanuts",
        )
    )
    choco_spread = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=540.0,
            total_carbs_g=58.0,
            total_sugars_g=56.0,
            added_sugars_g=45.0,
            protein_g=6.0,
            fibre_g=3.0,
            total_fat_g=31.0,
            saturated_fat_g=11.0,
            trans_fat_g=0.1,
            sodium_mg=60.0,
            ingredients_raw="Sugar, Palm Oil, Hazelnuts, Skimmed Milk Powder, Cocoa",
        )
    )
    s_pb = calculate_rankwise_score(
        natural_pb, "dairy_and_spreads", {"contains_nuts_or_seeds": True}
    )
    s_spread = calculate_rankwise_score(
        choco_spread, "spreads", {"oil_type": "palm"}
    )
    assert s_pb.rankwise_score is not None and s_spread.rankwise_score is not None
    assert s_pb.rankwise_score > s_spread.rankwise_score + 35.0


def test_instant_and_ready_to_eat_scoring() -> None:
    whole_wheat_noodles = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=390.0,
            total_carbs_g=66.0,
            total_sugars_g=2.5,
            added_sugars_g=1.0,
            protein_g=10.5,
            fibre_g=6.0,
            total_fat_g=8.5,
            saturated_fat_g=3.5,
            trans_fat_g=0.0,
            sodium_mg=650.0,
            ingredients_raw="Whole Wheat Flour (Atta), Sunflower Oil, Spices",
        )
    )
    fried_noodles = normalize_nutrition(
        RawNutritionInput(
            basis="100g",
            calories_kcal=445.0,
            total_carbs_g=61.0,
            total_sugars_g=4.0,
            added_sugars_g=3.0,
            protein_g=8.0,
            fibre_g=2.0,
            total_fat_g=17.0,
            saturated_fat_g=9.0,
            trans_fat_g=0.1,
            sodium_mg=1320.0,
            ingredients_raw="Refined Wheat Flour (Maida), Palm Oil, Salt, Flavour Enhancer",
        )
    )
    s_atta = calculate_rankwise_score(
        whole_wheat_noodles, "instant_and_ready_to_eat", {"contains_whole_grain": True}
    )
    s_maida = calculate_rankwise_score(
        fried_noodles,
        "instant_noodles",
        {"refined_flour_primary": True, "oil_type": "palm"},
    )
    assert s_atta.rankwise_score is not None and s_maida.rankwise_score is not None
    assert s_atta.rankwise_score > s_maida.rankwise_score + 20.0
