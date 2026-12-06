"""Unit tests for nutritional normalization and strict NULL != 0 invariants."""

import pytest

from app.services.normalizer import RawNutritionInput, normalize_nutrition


def test_per_serving_to_100g_conversion() -> None:
    raw = RawNutritionInput(
        basis="per_serving",
        serving_size_g_ml=25.0,
        calories_kcal=130.0,
        total_carbs_g=15.0,
        total_sugars_g=2.0,
        added_sugars_g=0.0,  # Explicit zero
        protein_g=2.5,
        fibre_g=1.5,
        total_fat_g=6.5,
        saturated_fat_g=1.0,
        trans_fat_g=0.0,  # Explicit zero
        sodium_mg=150.0,
        ingredients_raw="Potatoes, High Oleic Sunflower Oil, Salt",
    )

    norm = normalize_nutrition(raw)

    assert norm.nutrition_unit_basis == "100g"
    assert norm.calories_kcal == 520.0
    assert norm.total_carbs_g == 60.0
    assert norm.total_sugars_g == 8.0
    assert norm.added_sugars_g == 0.0
    assert norm.protein_g == 10.0
    assert norm.fibre_g == 6.0
    assert norm.total_fat_g == 26.0
    assert norm.saturated_fat_g == 4.0
    assert norm.trans_fat_g == 0.0
    assert norm.sodium_mg == 600.0
    assert norm.completeness_score == 1.0
    assert norm.missing_nutrients == []


def test_null_is_never_coerced_to_zero() -> None:
    raw = RawNutritionInput(
        basis="per_serving",
        serving_size_g_ml=20.0,
        calories_kcal=100.0,
        total_carbs_g=12.0,
        total_sugars_g=8.0,
        added_sugars_g=None,  # Unknown!
        protein_g=1.5,
        fibre_g=None,  # Unknown!
        total_fat_g=5.0,
        saturated_fat_g=3.0,
        trans_fat_g=None,  # Unknown!
        sodium_mg=40.0,
        ingredients_raw=None,
    )

    norm = normalize_nutrition(raw)

    assert norm.added_sugars_g is None
    assert norm.fibre_g is None
    assert norm.trans_fat_g is None
    assert norm.has_ingredients is False
    assert set(norm.missing_nutrients) == {"added_sugars_g", "fibre_g", "trans_fat_g"}
    # 7 present nutrients * 0.085 = 0.595
    assert norm.completeness_score == pytest.approx(0.595)


def test_liquid_unit_conversions_kj_and_salt() -> None:
    raw = RawNutritionInput(
        basis="per_serving",
        serving_size_g_ml=200.0,
        is_liquid=True,
        energy_kj=418.4,  # 100 kcal per 200ml -> 50 kcal per 100ml
        total_carbs_g=11.0,
        total_sugars_g=10.0,
        added_sugars_g=0.0,
        protein_g=0.5,
        fibre_g=0.0,
        total_fat_g=0.0,
        saturated_fat_g=0.0,
        trans_fat_g=0.0,
        salt_g=0.1,  # 40 mg Na per 200ml -> 20 mg per 100ml
        ingredients_raw="100% Tender Coconut Water",
    )

    norm = normalize_nutrition(raw)

    assert norm.nutrition_unit_basis == "100ml"
    assert norm.calories_kcal == pytest.approx(50.0)
    assert norm.sodium_mg == pytest.approx(20.0)
    assert norm.added_sugars_g == 0.0
    assert norm.completeness_score == 1.0


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="serving_size_g_ml"):
        normalize_nutrition(
            RawNutritionInput(basis="per_serving", serving_size_g_ml=None, calories_kcal=100.0)
        )

    with pytest.raises(ValueError, match="cannot be negative"):
        normalize_nutrition(RawNutritionInput(basis="100g", sodium_mg=-5.0))

    with pytest.raises(ValueError, match="saturated_fat_g"):
        normalize_nutrition(
            RawNutritionInput(basis="100g", total_fat_g=5.0, saturated_fat_g=8.0)
        )

    with pytest.raises(ValueError, match="added_sugars_g"):
        normalize_nutrition(
            RawNutritionInput(basis="100g", total_sugars_g=5.0, added_sugars_g=9.0)
        )
