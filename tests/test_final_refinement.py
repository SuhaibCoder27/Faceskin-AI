"""Expanded food list, meal and exercise preferences, complete PDF reports and the hidden preview images."""
import csv
import io
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import config  # noqa: E402
from modules import adapt, diet, exercise, i18n, questionnaire, report_generator, wellness  # noqa: E402

import audit_recommendations as audit  # noqa: E402


def foods():
    with open(config.FOOD_CSV, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


# ---------------------------------------------------------------- the food list
def test_food_list_has_at_least_250_entries_each_with_a_cited_source():
    rows = foods()
    assert len(rows) >= 250
    assert {r["source"] for r in rows} == {"INDB", "USDA SR Legacy"}
    assert len({r["food_code"] for r in rows}) == len(rows), "duplicate food codes"
    assert all(r["energy_kcal"] and r["serving_energy_kcal"] for r in rows), "an entry has no energy value"
    assert {r["entry_type"] for r in rows} == {"dish", "ingredient"}
    assert all(r["source"] == "INDB" for r in rows if r["entry_type"] == "dish")      # dishes are recipes, singles are USDA
    assert all(r["source"] == "USDA SR Legacy" for r in rows if r["entry_type"] == "ingredient")


def test_no_entry_has_an_implausible_serving_and_labels_are_known():
    for r in foods():
        assert float(r["serving_energy_kcal"]) <= 800, r["name"]
        assert r["cost_tier"] in ("affordable", "moderate", "premium")
        assert r["effort"] in ("none", "quick", "standard", "long")
        assert r["region"] in ("south", "north", "pan")


def test_food_list_covers_the_requested_groups():
    rows = foods()
    count = lambda pred: sum(1 for r in rows if pred(r))                      # noqa: E731
    assert count(lambda r: r["region"] == "south") >= 40                      # South Indian, including Tamil Nadu style dishes
    assert count(lambda r: r["region"] == "north") >= 40
    assert count(lambda r: r["diet_class"] == "vegan") >= 100
    assert count(lambda r: r["diet_class"] == "nonveg") >= 15
    for meal in ("breakfast", "lunch", "dinner"):
        assert count(lambda r: meal in r["meals"].split(",") and r["entry_type"] == "dish") >= 25, meal
    assert count(lambda r: "snack" in r["meals"].split(",") and "snack" in r["kinds"].split(",")) >= 30   # dishes and single foods
    assert count(lambda r: r["entry_type"] == "ingredient") >= 40
    assert count(lambda r: any(w in r["name"].lower() for w in ("millet", "jowar", "sorghum", "ragi", "bajra", "amaranth", "barley"))) >= 4
    assert count(lambda r: "dal" in r["name"].lower() or "lentil" in r["name"].lower() or "chickpea" in r["name"].lower()) >= 20


def test_single_foods_are_never_served_as_a_meal_on_their_own():
    plan = diet.build_plan(audit.make_profile(audit.BASE_FORM))
    ingredient_names = {r["name"] for r in foods() if r["entry_type"] == "ingredient" and "snack" not in r["kinds"].split(",")}
    served = {f["name"] for day in plan["days"] for meal in day["meals"].values() for f in meal}
    assert not (served & ingredient_names)


# ---------------------------------------------------------------- meal preferences
def base(**changes):
    return audit.make_profile({**audit.BASE_FORM, **changes})


def week_names(profile):
    plan = diet.build_plan(profile)
    return [f["name"] for day in plan["days"] for meal in day["meals"].values() for f in meal], plan


def test_allergies_are_applied_before_any_preference():
    """A liked food that contains a blocked allergen is never shown, however much it is liked."""
    liked = ["paneer", "curd", "milk", "ghee"]
    names, plan = week_names(base(allergies=["dairy"], likes=", ".join(liked)))
    rows = {r["name"]: r for r in foods()}
    assert names and not any("dairy" in rows[n]["allergens"].split(";") for n in names)
    names, _ = week_names(base(diet_type="vegan", likes="paneer, egg, chicken"))
    assert not any(rows[n]["diet_class"] != "vegan" for n in names)


def test_liked_foods_and_foods_at_home_come_first():
    plain, _ = week_names(base())
    liked, _ = week_names(base(likes="ragi, sprouted moong"))
    assert sum("moong" in n.lower() for n in liked) > sum("moong" in n.lower() for n in plain)
    home, _ = week_names(base(ingredients_have="potato, peas"))
    assert sum(("potato" in n.lower() or "pea" in n.lower() or "aloo" in n.lower() or "matar" in n.lower()) for n in home) \
        >= sum(("potato" in n.lower() or "pea" in n.lower() or "aloo" in n.lower() or "matar" in n.lower()) for n in plain)
    assert home != plain


def test_regional_preference_orders_dishes():
    rows = {r["name"]: r for r in foods()}
    share = lambda names, region: sum(rows[n]["region"] == region for n in names) / len(names)   # noqa: E731
    south, _ = week_names(base(region="south"))
    north, _ = week_names(base(region="north"))
    assert share(south, "south") > share(north, "south") and share(north, "north") > share(south, "north")


def test_cooking_time_budget_and_style_change_the_plan_transparently():
    rows = {r["name"]: r for r in foods()}
    rank = {"none": 0, "quick": 1, "standard": 2, "long": 3}
    avg = lambda names: sum(rank[rows[n]["effort"]] for n in names) / len(names)                  # noqa: E731
    quick, _ = week_names(base(cook_time="quick"))
    anyone, _ = week_names(base())
    assert avg(quick) < avg(anyone)
    cheap, plan = week_names(base(food_budget="affordable"))
    assert not any(rows[n]["cost_tier"] == "premium" for n in cheap)
    assert any("relative cost" in n for n in plan["notes"]) and not any("₹" in n or "Rs" in n for n in plan["notes"])
    one_pot, plan = week_names(base(meal_style="one_pot"))
    assert sum("onepot" in rows[n]["kinds"] for n in one_pot) > sum("onepot" in rows[n]["kinds"] for n in anyone)


def test_too_few_safe_foods_is_reported_and_nothing_unsafe_fills_the_gap():
    harsh = base(diet_type="vegan", allergies=["peanut", "tree_nut", "soy", "gluten", "sesame", "coconut", "mustard", "dairy"],
                 other_allergies="pea, lentil, rice, tomato, potato, onion, spinach, carrot, cabbage, apple, banana")
    plan = diet.build_plan(harsh)
    assert plan["warnings"], "a very restricted person must be told that options are limited"
    rows = {r["name"]: r for r in foods()}
    for day in plan["days"]:
        for meal in day["meals"].values():
            for f in meal:
                assert rows[f["name"]]["diet_class"] == "vegan"
                assert not set(rows[f["name"]]["allergens"].split(";")) & set(harsh["allergies"])
    names = {f["name"] for d in plan["days"] for m in d["meals"].values() for f in m}
    assert not any(w in " ".join(names).lower() for w in ("pea", "lentil", "tomato", "potato", "onion"))


def test_every_meal_has_safe_alternatives_not_already_in_the_week():
    plan = diet.build_plan(base())
    planned = {f["name"] for d in plan["days"] for m in d["meals"].values() for f in m}
    for meal, names in plan["alternatives"].items():
        assert names and not (set(names) & planned), meal


# ---------------------------------------------------------------- exercise coaching
def test_exercise_preferences_and_session_structure():
    plan = exercise.build_plan(base(preferred_activities=["breathing"], exercise_setting="home", limitations=[]))
    names = [d["name"] for d in plan["week"] if not d["rest"]]
    assert "Jogging" not in names and "Brisk walking" not in names and "Indoor brisk walking" in names
    for d in plan["week"]:
        if not d["rest"]:
            assert d["warm_up_minutes"] + d["main_minutes"] + d["cool_down_minutes"] == d["minutes"] and d["main_minutes"] > 0
            assert d["tip"]
    assert plan["recovery"] and plan["progression"] and "not personal training" in plan["not_a_trainer"]


def test_a_preference_cannot_bring_back_something_a_limitation_removed():
    plan = exercise.build_plan(base(preferred_activities=["jogging", "bodyweight"], limitations=["back"], fitness="regular"))
    assert not any(d["name"] in ("Jogging", "Beginner bodyweight exercises") for d in plan["week"])


def test_completing_everything_never_raises_intensity():
    profile = base(fitness="beginner")
    adjusted, notes = adapt.adjust(profile, {"consistency": "regular", "exercise": "too_easy"}, [])
    assert adjusted["minutes"] == profile["minutes"] and adjusted["experience"] == profile["experience"]
    assert exercise.level_of(adjusted) == exercise.level_of(profile)


# ---------------------------------------------------------------- the 250-profile audit
@pytest.fixture(scope="module")
def report():
    return audit.run()


def test_audit_has_250_plus_profiles_and_no_violation(report):
    assert report["profiles"] >= 250
    assert report["violations"] == {} and report["violation_count"] == 0
    assert report["reproducible_all_profiles"] is True
    assert report["restrictive_vegan_multi_allergy_profiles"] >= 20


def test_audit_every_new_answer_changes_the_diet_or_exercise(report):
    cov = report["coverage"]
    for label in ("favourite foods", "ingredients at home", "regional preference (north)", "cooking time",
                  "food budget (affordable)", "meal preference (light dinner)", "meal preference (protein)",
                  "meal preference (one-pot)"):
        assert "diet" in cov[label], label
    assert "exercise" in cov["exercise at home"] and "exercise" in cov["preferred activities"]
    assert report["effective"]["same_inputs_different_plans"] == 0


# ---------------------------------------------------------------- PDF
def _profile():
    return base(preferred_activities=["yoga"], exercise_setting="home", food_budget="affordable", region="south")


@pytest.fixture
def plain_pdf(monkeypatch):
    monkeypatch.setattr("reportlab.rl_config.pageCompression", 0)
    monkeypatch.setattr("reportlab.rl_config.useA85", 0)


def _text(pdf):
    return pdf.getvalue().decode("latin-1")


def test_session_pdf_has_profile_reasons_exercise_details_and_safety(plain_pdf):
    from modules import lifestyle, skincare
    p = _profile()
    built = wellness.build(None, p)
    pdf = report_generator.create_report(None, skincare.build_routine(None, p), diet.build_plan(p), exercise.build_plan(p),
                                         lifestyle.build_guidance(p), None, False, built, "en", p)
    text = _text(pdf)
    for needle in ("Your profile", "Why this plan was selected", "Warm-up and cool-down", "Rest and recovery",
                   "Safety precautions", "Seven-day diet plan", "Daily timetable", "Model limitations", "Medical disclaimer"):
        assert needle in text, needle


@pytest.fixture
def saved_plan(account_env):
    from extensions import db
    from models import User
    from modules import clock, plans
    with account_env.app_context():
        user = User(email="pdf@example.com", full_name="Pdf Tester", language="en", password_hash="x",
                    privacy_ack_at=clock.utcnow(), email_verified_at=clock.utcnow())
        db.session.add(user)
        db.session.commit()
        plan = plans.create_plan(user, None, _profile())
        yield account_env, user, plan


def test_saved_plan_pdf_matches_the_saved_plan_and_has_every_section(plain_pdf, saved_plan):
    app, user, plan = saved_plan
    from extensions import db
    from modules import plans
    plans.set_state(user, plan.activities[0].id, "done")
    plans.set_state(user, plan.activities[1].id, "skipped")
    plans.set_state(user, plan.activities[2].id, "unsuitable")
    plan.summary = {**plan.summary, "feedback": {"irritation": "none", "exercise": "right"}}
    db.session.commit()
    text = _text(report_generator.create_saved_plan_report(plan, user))
    for needle in ("Your profile", "Facial analysis results and limitations", "Personalized skincare routine and products",
                   "Seven-day meal plan", "Exercise schedule", "Daily timetable", "Why this plan was selected",
                   "Weekly feedback", "Activity completion status", "Safety precautions", "Recommendation limitations",
                   "Not suitable", "Skipped"):
        assert needle in text, needle
    # the meals printed are the saved meals of day 1, word for word
    day1 = [a.detail for a in plan.activities if a.day_number == 1 and a.kind == "Meal"]
    printed = re.sub(r"\s+", " ", text)
    assert all(first.split(",")[0].split("(")[0].strip()[:18] in printed for first in day1 if first)


def test_a_plan_saved_before_snapshots_still_prints_and_says_it_was_rebuilt(plain_pdf, saved_plan):
    app, user, plan = saved_plan
    from extensions import db
    summary = dict(plan.summary)
    summary.pop("snapshot")
    plan.summary = summary
    db.session.commit()
    text = _text(report_generator.create_saved_plan_report(plan, user))
    assert "saved before full details were stored" in text and "Why this plan was selected" in text


@pytest.mark.parametrize("lang", ["ta", "hi", "te"])
def test_pdf_text_is_fully_translated_in_each_language(saved_plan, lang, monkeypatch):
    """Every fixed sentence in the PDF has a translation (dish names may stay as written in the food data)."""
    app, user, plan = saved_plan
    user.language = lang
    missed = set()
    original = i18n.translate_text

    def record(text, language):
        out = original(text, language)
        if out == text and re.search(r"[A-Za-z]{4,}", text):
            missed.add(text)
        return out
    monkeypatch.setattr(i18n, "translate_text", record)
    pdf = report_generator.create_saved_plan_report(plan, user)
    assert len(pdf.getvalue()) > 20000
    foods_words = {r["name"].strip() for r in foods()}
    allowed = lambda t: (t in foods_words or re.fullmatch(r"[\d\-/ :|A-Za-z_()]*(Asia|Europe|America)/\w+.*", t)       # noqa: E731
                         or t.startswith(("FaceSkin", "Skin type:", "Acne:")) or re.fullmatch(r"[\d\- ]+\|? ?.*", t))
    real = sorted(t for t in missed if not allowed(t) and len(t) > 25)
    assert not real, real[:8]


# ---------------------------------------------------------------- the hidden preview images
@pytest.mark.parametrize("url,element", [("/upload", "preview"), ("/scanner", "shot")])
def test_hidden_preview_images_have_a_valid_src(url, element):
    from app import app
    from tests.conftest import sign_in
    client = sign_in(app.test_client())
    html = client.get(url).get_data(as_text=True)
    tag = re.search(rf'<img id="{element}"[^>]*>', html).group(0)
    assert 'src="data:image/gif;base64,' in tag and "alt=" in tag and "hidden" in tag
    assert "<img" not in re.sub(rf'<img id="{element}"[^>]*>', "", html) or all(
        "src=" in t for t in re.findall(r"<img [^>]*>", html))
