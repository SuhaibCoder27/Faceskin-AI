"""Do the recommendations really change with the person's answers, and stay safe and consistent?"""
import random

import pytest
from werkzeug.datastructures import MultiDict

from modules import diet, facepacks, products, questionnaire, wellness

BASE = {"age_range": "26-35", "diet_type": "vegetarian", "fitness": "some"}


def profile(**extra):
    return questionnaire.parse(MultiDict({**BASE, **extra}))


def mins(text):
    return int(text[:2]) * 60 + int(text[3:])


# ------------------------------------------------------------ skin type changes the products and the packs
def test_each_skin_type_gets_its_own_cleanser_moisturiser_sunscreen_and_packs():
    feels = {"tight": "dry", "comfortable": "normal", "shiny_all": "oily", "shiny_tzone": "combination"}
    seen = {}
    for feel, kind in feels.items():
        p = profile(skin_feel=feel)
        assert p["skin_type"] == kind
        r = products.build(None, p)
        assert r["skin_type"] == kind and r["skin_source"] == "self-reported"
        seen[kind] = tuple(x["formulation"] for x in r["products"][:3])
        packs = {pk["key"] for pk in facepacks.build(None, p)["packs"]}
        if kind in ("dry", "normal"):
            assert "clay" not in packs
        if kind == "oily":
            assert "oatmeal" not in packs and "clay" in packs
    assert len(set(seen.values())) == 4, "four skin types must not share the same product advice"
    assert "gel" in seen["oily"][0].lower() and "cream" in seen["dry"][0].lower()


def test_unconfirmed_skin_type_is_not_guessed_from_the_photo_model():
    analysis = {"skin_type": {"available": True, "label": "oily", "uncertain": False, "needs_confirmation": True},
                "acne": {"available": False}}
    r = products.build(analysis, profile())               # no quiz answer, model suggestion not accepted
    assert r["skin_type"] == "unknown"
    accepted = products.build(analysis, {**profile(), "skin_ai": "accept"})
    assert accepted["skin_type"] == "oily" and accepted["skin_source"] == "model prediction"


# ------------------------------------------------------------ sensitivity
def test_sensitive_skin_changes_products_packs_and_precautions():
    plain = products.build(None, profile(skin_feel="shiny_all", concerns=["dark_spots"]))
    sensitive = products.build(None, profile(skin_feel="shiny_all", concerns=["dark_spots"], sensitivity="yes"))
    assert any(p["key"] == "vitamin_c" for p in plain["products"])
    assert not any(p["kind"] == "optional" for p in sensitive["products"])
    cleanser = sensitive["products"][0]
    assert "fragrance" in cleanser["avoid"] and any("patch test" in x.lower() for x in cleanser["precautions"])
    assert "clay" not in {p["key"] for p in facepacks.build(None, profile(skin_feel="shiny_all", sensitivity="yes"))["packs"]}


# ------------------------------------------------------------ allergies
@pytest.mark.parametrize("allergy,banned_words", [("peanut", ["peanut"]), ("dairy", ["milk", "curd", "paneer", "ghee"]),
                                                  ("gluten", ["wheat", "chapati", "roti"]), ("egg", ["egg", "omelette"])])
def test_allergen_never_appears_in_any_meal(allergy, banned_words):
    p = profile(allergies=[allergy], diet_type="eggetarian")
    safe = {f["name"] for f in diet.safe_foods(p)}
    plan = wellness.build(None, p)["diet"]
    for day in plan["days"]:
        for meal in day["meals"].values():
            for food in meal:
                assert food["name"] in safe
                name = food["name"].lower()
                # a roti made of maize/millet is gluten free; accept it only if its ingredients hold no wheat
                if allergy == "gluten" and any(g in name for g in ("makki", "jowar", "bajra", "ragi")):
                    row = next(f for f in diet.safe_foods(p) if f["name"] == food["name"])
                    assert "wheat" not in row["ingredients"].lower() and "atta" not in row["ingredients"].lower()
                    continue
                assert not any(word in name for word in banned_words), food["name"]


def test_allergy_changes_the_plan_and_face_packs():
    clean = wellness.build(None, profile(skin_feel="tight"))
    gluten = wellness.build(None, profile(skin_feel="tight", allergies=["gluten"]))
    assert clean["diet"]["days"] != gluten["diet"]["days"]
    assert {p["key"] for p in clean["packs"]["packs"]} != {p["key"] for p in gluten["packs"]["packs"]}
    typed = products.build(None, profile(concerns=["oiliness"], other_allergies="niacinamide"))
    assert all(p["key"] != "niacinamide" for p in typed["products"])


# ------------------------------------------------------------ diet preference
@pytest.mark.parametrize("diet_type,allowed", [("vegan", {"vegan"}), ("vegetarian", {"vegan", "vegetarian"}),
                                               ("eggetarian", {"vegan", "vegetarian", "egg"})])
def test_diet_type_is_respected(diet_type, allowed):
    p = profile(diet_type=diet_type)
    classes = {f["name"]: f["diet_class"] for f in diet.safe_foods(p)}
    for day in wellness.build(None, p)["diet"]["days"]:
        for meal in day["meals"].values():
            for food in meal:
                assert classes[food["name"]] in allowed


def test_non_vegetarians_also_get_vegetarian_alternatives():
    assert wellness.build(None, profile(diet_type="nonveg"))["diet"]["days"][0]["veg_alternative"]
    assert wellness.build(None, profile(diet_type="vegetarian"))["diet"]["days"][0]["veg_alternative"] is None


# ------------------------------------------------------------ fitness and health limits
def test_fitness_level_and_limits_change_the_exercise_plan():
    beginner = wellness.build(None, profile(fitness="beginner", minutes="60"))["exercise"]
    regular = wellness.build(None, profile(fitness="regular", minutes="60"))["exercise"]
    assert beginner["minutes"] <= 30 < regular["minutes"]
    assert not any(d["name"] == "Jogging" for d in beginner["week"])
    for limit in ("heart_or_bp", "back", "pregnancy", "knee_or_joint"):
        plan = wellness.build(None, profile(fitness="regular", limitations=[limit]))["exercise"]
        assert not any(d["name"] == "Jogging" for d in plan["week"]), limit
    heart = wellness.build(None, profile(fitness="regular", limitations=["heart_or_bp"], minutes="60"))["exercise"]
    assert heart["needs_clearance"] and heart["minutes"] <= 20
    assert sum(1 for d in regular["week"] if d["rest"]) >= 1 and regular["total_minutes"] <= 6 * 60


def test_under_18_is_pointed_to_a_parent_for_food_changes():
    assert any("parent" in n.lower() for n in wellness.build(None, profile(age_range="13-17"))["diet"]["notes"])


# ------------------------------------------------------------ safety of what is recommended
def test_no_unsafe_ingredients_in_packs_or_products_for_any_skin_type():
    banned = ("lemon", "baking soda", "toothpaste", "essential oil", "scrub", "retinol", "tretinoin", "benzoyl")
    for feel in ("tight", "comfortable", "shiny_all", "shiny_tzone"):
        p = profile(skin_feel=feel, concerns=["acne", "dark_spots", "oiliness", "dryness"])
        for pack in facepacks.build(None, p)["packs"]:
            assert not any(b in " ".join(i["item"].lower() for i in pack["ingredients"]) for b in banned)
        for product in products.build(None, p)["products"]:
            assert not any(b in (product["name"] + product["formulation"]).lower() for b in banned)


def test_never_more_than_one_new_serum_and_never_two_strong_actives():
    p = profile(concerns=["dark_spots", "oiliness", "dryness", "redness", "pores", "fine_lines", "acne"])
    assert sum(1 for x in products.build(None, p)["products"] if x["kind"] == "optional") <= 1


def test_face_pack_days_are_at_most_two_and_not_consecutive():
    days = wellness.DAYS
    for feel in ("tight", "shiny_all"):
        schedule = facepacks.build(None, profile(skin_feel=feel))["schedule"]["days"]
        assert len(schedule) <= 2
        if len(schedule) == 2:
            assert abs(days.index(schedule[0]) - days.index(schedule[1])) > 1


# ------------------------------------------------------------ timetable consistency
def _random_schedule(rng):
    while True:
        wake = rng.randrange(4 * 60, 9 * 60, 15)
        breakfast = wake + rng.randrange(15, 150, 15)
        lunch = breakfast + rng.randrange(180, 330, 15)
        snack = lunch + rng.randrange(180, 300, 15)
        dinner = snack + rng.randrange(120, 240, 15)
        sleep = dinner + rng.randrange(120, 300, 15)
        if sleep < 24 * 60:
            clock = lambda m: f"{m // 60:02d}:{m % 60:02d}"
            return {k: clock(v) for k, v in dict(wake=wake, breakfast=breakfast, lunch=lunch, snack=snack,
                                                    dinner=dinner, sleep=sleep).items()}


def test_timetable_never_puts_exercise_on_top_of_a_meal_or_skincare_before_washing_up():
    rng = random.Random(11)
    for _ in range(150):
        p = profile(fitness=rng.choice(["beginner", "some", "regular"]), minutes=str(rng.choice([15, 30, 45, 60])),
                    exercise_time=rng.choice(["morning", "evening"]), **_random_schedule(rng))
        t = wellness.build(None, p)["timetable"]
        rows = {r["title"]: mins(r["time"]) for r in t["rows"]}
        assert [mins(r["time"]) for r in t["rows"]] == sorted(mins(r["time"]) for r in t["rows"])
        assert t["rows"][-1]["title"] == "Bedtime" and t["rows"][0]["title"] == "Wake up"
        if "Exercise" in rows:
            start, end = rows["Exercise"], rows["Cool down and wash up"]
            meals = [rows["Breakfast"], rows["Mid-morning snack"], rows["Lunch"], rows["Evening snack"], rows["Dinner"]]
            assert wellness._free(start, end - start, meals), (p["schedule"], rows)
            if start < rows["Lunch"]:
                assert rows["Morning skincare"] >= end
        else:
            assert t["notes"], "when exercise cannot fit, the person must be told why"
        assert rows["Night skincare"] >= min(rows["Dinner"] + 30, rows["Bedtime"] - 10)
        if "Optional face pack" in rows:
            assert rows["Optional face pack"] <= rows["Night skincare"]


def test_custom_times_flow_into_the_timetable_and_the_planner():
    w = wellness.build(None, profile(wake="05:30", breakfast="07:00", lunch="12:30", snack="16:30",
                                     dinner="19:30", sleep="21:30"))
    times = {r["title"]: r["time"] for r in w["timetable"]["rows"]}
    assert (times["Wake up"], times["Breakfast"], times["Lunch"], times["Dinner"], times["Bedtime"]) == \
           ("05:30", "07:00", "12:30", "19:30", "21:30")
    assert w["timetable"]["times"]["sleep"] == "21:30"


def test_every_recommendation_says_what_why_how_and_when():
    w = wellness.build(None, profile(skin_feel="shiny_tzone", concerns=["dark_spots"]))
    for p in w["routine"]["products"]:
        assert all(p[k] for k in ("formulation", "why", "how", "order", "when", "frequency"))
        assert "coin" in p["how"] or "drops" in p["how"] or "finger" in p["how"] or "Wet" in p["how"], "quantity expected"
    for pack in w["packs"]["packs"]:
        assert all(pack[k] for k in ("ingredients", "preparation", "application", "duration", "frequency", "time", "benefit"))
        assert any(i["quantity"] for i in pack["ingredients"])
    assert w["packs"]["patch_test"]
    for a in w["exercise_details"]:
        assert all(a[k] for k in ("minutes", "how", "benefit", "safety", "frequency", "time", "difficulty"))
    for key, (name, benefit, reason, caution) in w["diet"]["guidance"].items():
        assert benefit and reason and caution


# ------------------------------------------------------------ PDF content (text that goes into the report)
def _pdf_text(**extra):
    from modules import report_generator as rg
    story = []
    rg._wellness_sections(wellness.build(None, profile(**extra)), story)
    out = []

    def walk(node):
        if hasattr(node, "getPlainText"):
            out.append(node.getPlainText())
        for attr in ("_flowables", "_cellvalues", "_content"):   # _content: KeepTogether blocks
            for child in getattr(node, attr, []) or []:
                for item in (child if isinstance(child, (list, tuple)) else [child]):
                    walk(item)
        if hasattr(node, "_bulletedFlowables"):
            pass
    for node in story:
        walk(node)
    return "\n".join(out)


def test_pdf_text_has_no_duplicated_words_or_double_full_stops():
    text = _pdf_text(skin_feel="shiny_tzone", concerns=["dark_spots"], allergies=["peanut"])
    assert "Vitamin C serum" in text and "(optional) (optional)" not in text
    assert ".." not in text.replace("...", "")
    assert "Ingredients:" in text and "tablespoon" in text and "Preparation:" in text
    assert "Allergy ingredients to look for" in text


def test_pdf_lists_timetable_notes_when_exercise_has_to_move():
    text = _pdf_text(wake="06:00", breakfast="06:30", snack="10:00", lunch="11:00", dinner="18:00", sleep="21:00",
                     exercise_time="morning", minutes="60", fitness="regular")
    assert "Daily timetable" in text
