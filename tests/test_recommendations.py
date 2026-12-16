"""Skincare, diet, allergy filtering, exercise, lifestyle and BMI rules."""
import itertools

import pytest

from modules import bmi, diet, exercise, lifestyle, skincare
from modules.food_tags import tag_ingredients
from training.common import scan_dataset, split_by_subject


def test_bmi_value_and_categories():
    result = bmi.calculate_bmi(170, 70, 25)
    assert result["bmi"] == 24.2
    assert result["category"] == "Normal range"
    assert result["category_asian_indian"] == "Overweight"


def test_bmi_has_no_adult_category_for_children():
    assert bmi.calculate_bmi(140, 35, 12)["category"] is None


def test_bmi_rejects_impossible_values():
    with pytest.raises(ValueError):
        bmi.calculate_bmi(20, 70, 25)


def test_skincare_without_models_uses_self_report():
    analysis = {"skin_type": {"available": False}, "acne": {"available": False}}
    routine = skincare.build_routine(analysis, {"skin_type": "oily"})
    assert (routine["skin_type"], routine["skin_source"]) == ("oily", "self-reported")
    assert routine["acne"] == "unknown"


def test_skincare_ignores_uncertain_prediction():
    analysis = {"skin_type": {"available": True, "uncertain": True, "label": "dry"}}
    assert skincare.build_routine(analysis, {})["skin_type"] == "unknown"


def test_severe_acne_advises_a_dermatologist():
    routine = skincare.build_routine(None, {"acne_level": "severe", "sensitivity": "yes"})
    assert "dermatologist" in routine["dermatologist"]
    assert routine["sensitive_tips"]


@pytest.mark.parametrize("ingredients, allergen", [
    (["Milk, whole, Cow"], "dairy"), (["Ghee, butter"], "dairy"), (["ground nuts"], "peanut"),
    (["Wheat, semolina"], "gluten"), (["Asafoetida"], "gluten"), (["cashew nut"], "tree_nut"),
    (["Egg, poultry, whole"], "egg"), (["Gingelly seeds"], "sesame"), (["prawns"], "shellfish"),
])
def test_allergens_are_found(ingredients, allergen):
    assert allergen in tag_ingredients(ingredients)["allergens"]


def test_no_false_allergens():
    tags = tag_ingredients(["coconut milk", "brinjal (eggplant)", "butter beans", "buckwheat"])
    assert tags["allergens"] == ["coconut"]
    assert tags["diet_class"] == "vegan"


def test_uncertain_ingredients_are_marked_unknown():
    assert tag_ingredients(["stock cubes, vegetable"])["allergen_info"] == "unknown"
    assert tag_ingredients([])["allergen_info"] == "unknown"


@pytest.mark.parametrize("diet_type, forbidden", [
    ("vegan", {"vegetarian", "egg", "nonveg"}),
    ("vegetarian", {"egg", "nonveg"}),
    ("eggetarian", {"nonveg"}),
])
def test_diet_type_is_respected(diet_type, forbidden):
    foods = diet.safe_foods({"diet_type": diet_type})
    assert foods
    assert not forbidden & {f["diet_class"] for f in foods}


@pytest.mark.parametrize("pair", list(itertools.combinations(diet.allergen_labels(), 2)))
def test_allergy_filter_never_lets_an_allergen_through(pair):
    for food in diet.safe_foods({"diet_type": "nonveg", "allergies": list(pair)}):
        assert not set(pair) & set((food["allergens"] or "").split(";"))
        assert food["allergen_info"] == "known"


def test_typed_allergy_and_dislike_are_excluded():
    foods = diet.safe_foods({"diet_type": "nonveg", "other_allergies": ["brinjal"],
                             "dislikes": ["mushroom"]})
    for food in foods:
        text = (food["name"] + food["ingredients"]).lower()
        assert "brinjal" not in text and "mushroom" not in text


def test_week_plan_has_seven_days_and_is_repeatable():
    profile = {"age": 22, "diet_type": "vegetarian", "south_indian": True}
    plan = diet.build_plan(profile)
    assert len(plan["days"]) == 7
    assert all(plan["days"][0]["meals"][m] for m in diet.MEALS)
    assert plan == diet.build_plan(profile)
    assert "unavailable" in plan["gl_note"]


def test_main_dishes_do_not_repeat_within_a_day():
    plan = diet.build_plan({"age": 30, "diet_type": "nonveg"})
    for day in plan["days"]:
        mains = [meal[0]["name"] for meal in day["meals"].values() if meal]
        assert len(mains) == len(set(mains))


def test_diet_needs_age_and_type():
    assert diet.build_plan({"diet_type": "vegan"}) is None


PROFILE = {"age": 22, "fitness_goal": "endurance", "minutes": 60,
           "activity_level": "high", "experience": "intermediate"}


def test_exercise_plan_has_a_rest_day():
    plan = exercise.build_plan(PROFILE)
    assert len(plan["week"]) == 7
    assert any(d["rest"] for d in plan["week"])
    assert any(d["name"] == "Jogging" for d in plan["week"])


def test_limitations_make_the_plan_gentler():
    plan = exercise.build_plan({**PROFILE, "limitations": ["heart_or_bp"]})
    names = {d["name"] for d in plan["week"]}
    assert "Jogging" not in names and "Beginner bodyweight exercises" not in names
    assert plan["needs_clearance"] and plan["minutes"] <= 20


def test_exercise_needs_answers():
    assert exercise.build_plan({"age": 22}) is None


def test_lifestyle_uses_only_reported_values():
    assert lifestyle.build_guidance({})["personal"] == []
    assert lifestyle.build_guidance({"sleep_hours": 5})["personal"]


def test_dataset_split_has_no_leakage(tmp_path):
    import cv2
    import numpy as np
    rng = np.random.default_rng(0)
    for label in ("dry", "oily"):
        (tmp_path / label).mkdir()
        for i in range(20):
            cv2.imwrite(str(tmp_path / label / f"{i}.png"),
                        rng.integers(0, 255, (16, 16, 3), np.uint8))
    first = (tmp_path / "dry" / "0.png").read_bytes()
    (tmp_path / "dry" / "copy.png").write_bytes(first)
    rows = "".join(f"{c}/{i}.png,{c}{i // 2}\n" for c in ("dry", "oily") for i in range(20))
    (tmp_path / "subjects.csv").write_text("file,subject\n" + rows, encoding="utf-8")

    samples, report = scan_dataset(tmp_path, ["dry", "oily"])
    assert len(report["duplicates"]) == 1
    train, val, test = split_by_subject(samples, seed=1)
    subjects = [{s[2] for s in part} for part in (train, val, test)]
    assert train and val and test
    assert not (subjects[0] & subjects[1] or subjects[0] & subjects[2] or subjects[1] & subjects[2])


def test_very_severe_prediction_reaches_the_routine():
    analysis = {"acne": {"available": True, "uncertain": False, "label": "very_severe"}}
    routine = skincare.build_routine(analysis, {})
    assert (routine["acne"], routine["acne_source"]) == ("very_severe", "model prediction")
    assert "dermatologist" in routine["dermatologist"]


def test_diet_uses_a_confident_acne_prediction_only():
    profile = {"age": 22, "diet_type": "vegetarian"}
    sure = {"acne": {"available": True, "uncertain": False, "label": "moderate"}}
    unsure = {"acne": {"available": True, "uncertain": True, "label": "moderate"}}
    assert any("free sugar" in n for n in diet.build_plan(profile, sure)["notes"])
    assert diet.build_plan(profile, unsure) == diet.build_plan(profile)
    chosen = diet.build_plan({**profile, "diet_goal": "protein"}, sure)
    assert not any("free sugar" in n for n in chosen["notes"])


def test_allergy_filter_still_applies_with_a_prediction():
    sure = {"acne": {"available": True, "uncertain": False, "label": "severe"}}
    profile = {"age": 22, "diet_type": "nonveg", "allergies": ["dairy", "peanut"]}
    allowed = {f["name"] for f in diet.safe_foods(profile)}
    plan = diet.build_plan(profile, sure)
    used = {f["name"] for d in plan["days"] for meal in d["meals"].values() for f in meal}
    assert used and used <= allowed


def test_glycaemic_load_needs_gi_carbohydrate_and_serving():
    food = {"source": "INDB", "serving_unit": "bowl", "serving_carb_g": 40.0}
    assert diet.glycaemic_load(food, 55) == 22.0
    assert diet.glycaemic_load(food, None) is None
    assert diet.glycaemic_load({**food, "serving_carb_g": None}, 55) is None
    assert diet.glycaemic_load({**food, "serving_unit": None}, 55) is None
    usda = {**food, "source": "USDA SR Legacy", "serving_fibre_g": 10.0}
    assert diet.glycaemic_load(usda, 50) == 15.0
    assert diet.glycaemic_load({**usda, "serving_fibre_g": None}, 50) is None


def test_gi_without_source_and_licence_is_ignored(tmp_path, monkeypatch):
    path = tmp_path / "gi.csv"
    path.write_text("food_code,gi,source,licence\nA,50,Study X,CC BY\nB,60,,CC BY\n"
                    "C,70,Study Y,\nD,abc,Study Z,CC BY\n", encoding="utf-8")
    monkeypatch.setattr("config.GI_CSV", path)
    assert diet.gi_values() == {"A": 50.0}


def test_no_gi_values_are_shipped():
    assert diet.gi_values() == {}
