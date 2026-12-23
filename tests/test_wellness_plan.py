"""Tests for the questionnaire, product engine, face packs, timetable, weekly planner and PDF."""
import re

import pytest
from werkzeug.datastructures import MultiDict

from modules import facepacks, products, questionnaire, wellness
from modules.validation import FormError

BASE = {"age_range": "26-35", "diet_type": "vegetarian", "fitness": "beginner"}


def form(**extra):
    return MultiDict({**BASE, **extra})       # extra answers replace the defaults


def profile(**extra):
    return questionnaire.parse(form(**extra))


# ---------------------------------------------------------------- questionnaire
def test_skin_type_comes_only_from_the_answers():
    assert profile(skin_feel="shiny_tzone")["skin_type"] == "combination"
    assert profile(skin_feel="tight")["skin_type"] == "dry"
    assert profile(skin_feel="unsure", tight_after_wash="yes")["skin_type"] == "dry"
    assert "skin_type" not in profile(skin_feel="unsure")      # unknown stays unknown


def test_questionnaire_rejects_bad_input():
    with pytest.raises(FormError):
        questionnaire.parse(MultiDict({"diet_type": "vegetarian", "fitness": "beginner"}))   # no age
    with pytest.raises(FormError):
        profile(wake="25:99")
    with pytest.raises(FormError):
        profile(diet_type="carnivore")


def test_restrictions_become_dislikes():
    p = profile(restrictions=["no_onion_garlic", "avoid_dairy"])
    assert {"onion", "garlic", "curd"} <= set(p["dislikes"])


# ---------------------------------------------------------------- products
def test_core_products_always_present_and_complete():
    r = products.build(None, profile(skin_feel="shiny_all"))
    assert [p["key"] for p in r["products"][:3]] == ["cleanser", "moisturiser", "sunscreen"]
    for p in r["products"]:
        for field in ("formulation", "look_for", "avoid", "why", "how", "order", "when", "frequency", "precautions"):
            assert p[field], (p["name"], field)
    assert "gel" in r["products"][0]["formulation"].lower()
    assert [s["step"] for s in r["morning"]][-1] == "Sunscreen"
    assert r["night"][0]["step"] == "Remove"


def test_unknown_skin_type_is_not_guessed():
    r = products.build(None, profile())
    assert r["skin_type"] == "unknown" and r["skin_source"] == "not available"


def test_sensitive_skin_gets_no_active_serum():
    r = products.build(None, profile(sensitivity="yes", concerns=["dark_spots"]))
    assert all(p["kind"] == "core" for p in r["products"])
    assert any("skipped" in s for s in r["skipped"])


def test_one_optional_serum_at_most_and_vitamin_c_in_morning():
    r = products.build(None, profile(concerns=["dark_spots", "oiliness", "dryness"], skin_feel="shiny_all"))
    serums = [p for p in r["products"] if p["kind"] == "optional"]
    assert len(serums) == 1 and serums[0]["key"] == "vitamin_c"
    assert any("vitamin c" in s["product"].lower() for s in r["morning"])
    assert not any("vitamin c" in s["product"].lower() for s in r["night"])


def test_low_budget_prescription_and_active_use_skip_serums():
    for extra in ({"budget": "low"}, {"existing_products": ["prescription"]}, {"existing_products": ["active"]}):
        r = products.build(None, profile(concerns=["dark_spots"], **extra))
        assert all(p["kind"] == "core" for p in r["products"]), extra


def test_typed_allergy_removes_matching_serum():
    r = products.build(None, profile(concerns=["oiliness"], other_allergies="niacinamide"))
    assert all(p["key"] != "niacinamide" for p in r["products"])


def test_no_brand_or_price_is_invented():
    text = repr(products.build(None, profile(concerns=["acne"]))).lower()
    assert "₹" not in text and "rs." not in text and " mrp" not in text


def test_acne_note_asks_pharmacist_and_prescribes_nothing():
    r = products.build(None, profile(concerns=["acne"], skin_feel="shiny_all"))
    text = " ".join(r["notes"]).lower()
    assert "pharmacist" in text
    assert "retinoid" not in " ".join(p["name"].lower() for p in r["products"])


# ---------------------------------------------------------------- face packs
BANNED = ("lemon", "baking soda", "toothpaste", "essential oil", "scrub")


def test_packs_never_contain_banned_ingredients():
    for skin in ("tight", "comfortable", "shiny_all", "shiny_tzone"):
        for pack in facepacks.build(None, profile(skin_feel=skin))["packs"]:
            ingredients = " ".join(i["item"].lower() for i in pack["ingredients"])
            assert not any(b in ingredients for b in BANNED)
            assert pack["ingredients"] and pack["preparation"] and pack["duration"] and pack["do_not_use"]


def test_clay_only_for_oily_or_combination():
    assert all(p["key"] != "clay" for p in facepacks.build(None, profile(skin_feel="tight"))["packs"])
    assert any(p["key"] == "clay" for p in facepacks.build(None, profile(skin_feel="shiny_all"))["packs"])


def test_gluten_allergy_removes_oat_packs():
    keys = {p["key"] for p in facepacks.build(None, profile(skin_feel="tight", allergies=["gluten"]))["packs"]}
    assert "oatmeal" not in keys and "oat_aloe" not in keys and "aloe" in keys


@pytest.mark.parametrize("extra", [{"skin_irritated": "yes"}, {"existing_products": ["prescription"]},
                                   {"concerns": ["acne"], "skin_feel": "shiny_all"}])
def test_hard_stops_give_no_pack(extra):
    if extra.get("concerns"):
        extra = {**extra}
        p = profile(**extra)
        p["acne_level"] = "moderate"
    else:
        p = profile(**extra)
    result = facepacks.build(None, p)
    assert result["recommended"] is False and result["packs"] == [] and result["stops"]


def test_pack_schedule_never_exceeds_twice_a_week():
    schedule = facepacks.build(None, profile(skin_feel="tight"))["schedule"]
    assert 1 <= len(schedule["days"]) <= 2


# ---------------------------------------------------------------- timetable and weekly planner
def test_timetable_is_in_clock_order_and_uses_custom_times():
    w = wellness.build(None, profile(wake="05:45", sleep="22:00", exercise_time="evening"))
    rows = w["timetable"]["rows"]
    assert rows[0]["time"] == "05:45" and rows[-1]["time"] == "22:00"
    times = [r["time"] for r in rows]
    assert times == sorted(times)
    assert {"Breakfast", "Lunch", "Dinner", "Morning skincare", "Night skincare", "Exercise", "Bedtime"} <= {r["title"] for r in rows}


def test_short_sleep_is_pointed_out():
    w = wellness.build(None, profile(wake="05:00", sleep="23:30"))
    assert "below" in w["timetable"]["sleep_note"]


def test_weekly_planner_has_seven_days_unique_ids_and_a_rest_day():
    w = wellness.build(None, profile())
    assert [d["day"] for d in w["weekly"]] == wellness.DAYS
    ids = [i["id"] for d in w["weekly"] for i in d["items"]]
    assert len(ids) == len(set(ids))
    assert any(i["kind"] == "Rest" for d in w["weekly"] for i in d["items"])
    packs = [d for d in w["weekly"] if any(i["kind"] == "Optional" for i in d["items"])]
    assert len(packs) <= 2


def test_nonveg_user_sees_a_vegetarian_alternative():
    w = wellness.build(None, profile(diet_type="nonveg"))
    assert w["diet"]["days"][0]["veg_alternative"]["lunch"]
    assert wellness.build(None, profile())["diet"]["days"][0]["veg_alternative"] is None


def test_peanut_allergy_never_appears_in_meals():
    w = wellness.build(None, profile(allergies=["peanut"]))
    names = " ".join(f["name"].lower() for d in w["diet"]["days"] for m in d["meals"].values() for f in m)
    assert "peanut" not in names


def test_exercise_follows_limitations():
    w = wellness.build(None, profile(limitations=["heart_or_bp"]))
    assert w["exercise"]["needs_clearance"] is True
    assert not any(d["name"] == "Jogging" for d in w["exercise"]["week"])


# ---------------------------------------------------------------- web pages and PDF
@pytest.fixture
def client():
    from app import app
    app.config["TESTING"] = True
    with app.test_client() as c:
        from conftest import sign_in
        yield sign_in(c)


def token(client):
    page = client.get("/questions").get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([0-9a-f]+)"', page).group(1)


def answer(client, **extra):
    data = {"csrf_token": token(client), **BASE, **extra}
    return client.post("/questions", data=data, follow_redirects=False)


def test_plan_page_asks_for_answers_first(client):
    assert b"Answer a few questions first" in client.get("/my-plan").data


def test_full_flow_page_and_pdf(client):
    response = answer(client, skin_feel="shiny_tzone", concerns=["dark_spots"], allergies=["peanut"])
    assert response.status_code == 302 and response.headers["Location"].endswith("/my-plan")
    page = client.get("/my-plan").get_data(as_text=True)
    for heading in ("Skincare products to look for", "Morning and night routine", "Optional homemade face packs",
                    "Indian diet plan", "Exercise plan", "Daily timetable", "Weekly wellness planner"):
        assert heading in page
    assert "self-reported" in page
    pdf = client.post("/report/download", data={"csrf_token": token(client)})
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")
    assert len(pdf.data) > 8000


def test_timings_can_be_changed(client):
    answer(client)
    client.post("/my-plan/timings", data={"csrf_token": token(client), "wake": "05:30", "breakfast": "07:00",
                                          "lunch": "12:30", "snack": "16:30", "dinner": "19:30", "sleep": "21:30"})
    assert b"05:30" in client.get("/my-plan").data


def test_bad_time_is_refused_without_a_crash(client):
    r = client.post("/questions", data={"csrf_token": token(client), **BASE, "wake": "banana"})
    assert r.status_code == 200 and b"must be a time" in r.data


def test_post_without_csrf_is_rejected(client):
    assert client.post("/questions", data=BASE).status_code == 400


def test_invalid_upload_is_rejected_cleanly(client):
    import io
    t = token(client)
    for name, data in (("note.txt", b"not an image"), ("fake.png", b"\x89PNG broken")):
        r = client.post("/analyse", data={"csrf_token": t, "consent": "yes", "image": (io.BytesIO(data), name)},
                        content_type="multipart/form-data")
        assert r.status_code == 400 and r.get_json()["errors"]


def test_home_page_describes_the_new_flow(client):
    page = client.get("/").get_data(as_text=True)
    assert "Your plan" in page and "Trained CNNs" not in page


def test_results_page_keeps_model_metrics_in_a_collapsed_section(client, small_face_allowed):
    import io
    import cv2
    image = cv2.imencode(".png", cv2.imread("tests/fixtures/astronaut.png"))[1].tobytes()
    r = client.post("/analyse", data={"csrf_token": token(client), "consent": "yes",
                                      "image": (io.BytesIO(image), "a.png")}, content_type="multipart/form-data")
    assert r.status_code == 200
    page = client.get("/results").get_data(as_text=True)
    assert "<details" in page and page.index("<details") < page.index("Model prediction")
    assert "under-eye" in page.lower()
