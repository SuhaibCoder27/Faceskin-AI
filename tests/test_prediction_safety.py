"""Safety wording and routing added after the Acne V2 review: severe photos point to a doctor, uncertain stays uncertain."""
import io
import re

from app import app
from conftest import png_bytes, sign_in
from modules import skincare

SEVERE = {"available": True, "label": "severe", "confidence": 71.0, "uncertain": False,
          "probabilities": {"severe": 71.0, "moderate": 29.0}, "notes": []}


def page(client, photo, monkeypatch, acne):
    from modules.acne_classifier import acne_model
    monkeypatch.setattr(acne_model, "predict", lambda face: dict(acne))
    monkeypatch.setattr("modules.clear_skin_check.spot_evidence",
                        lambda *a: {"spots": 9, "needed": 3, "evidence": True})
    token = re.search(r'name="csrf-token" content="(\w+)"', client.get("/upload").get_data(as_text=True)).group(1)
    client.post("/analyse", data={"consent": "yes", "csrf_token": token, "image": (io.BytesIO(png_bytes(photo)), "a.png")})
    return client.get("/skincare").get_data(as_text=True)


def test_a_severe_photo_suggestion_points_to_a_dermatologist_even_before_it_is_accepted(photo, small_face_allowed, monkeypatch):
    app.config["TESTING"] = True
    html = page(sign_in(app.test_client()), photo, monkeypatch, SEVERE)
    assert "please see a dermatologist soon" in html and "whether or not you accept the suggestion" in html


def test_a_mild_photo_suggestion_does_not_get_the_severe_note(photo, small_face_allowed, monkeypatch):
    app.config["TESTING"] = True
    mild = {**SEVERE, "label": "mild", "probabilities": {"mild": 71.0, "moderate": 29.0}}
    html = page(sign_in(app.test_client()), photo, monkeypatch, mild)
    assert "Photo suggests" in html and "please see a dermatologist soon" not in html


def test_an_uncertain_suggestion_is_labelled_low_confidence(photo, small_face_allowed, monkeypatch):
    app.config["TESTING"] = True
    html = page(sign_in(app.test_client()), photo, monkeypatch, {**SEVERE, "confidence": 41.0, "uncertain": True})
    assert "(low confidence)" in html


def test_severe_gives_gentle_only_care_and_a_doctor_message():
    routine = skincare.build_routine({}, {"acne_level": "severe"})
    assert "dermatologist" in routine["dermatologist"].lower()
    assert any("gentle cleanser" in tip for tip in routine["tips"])


def test_worsening_skin_is_on_the_see_a_doctor_list():
    routine = skincare.build_routine({}, {})
    assert any("getting worse quickly" in item for item in routine["see_doctor"])


def test_generic_tips_never_name_foods_that_people_with_common_allergies_or_diets_avoid():
    """Found in the persona check: a dairy-allergic user was told to drink buttermilk, a vegetarian to eat eggs."""
    from modules import diet, wellness
    import json
    import config
    generic = " ".join(diet.HYDRATION) + wellness.MEAL_GUIDANCE["breakfast"][1] + \
        json.dumps(json.loads((config.DATA_DIR / "lifestyle_rules.json").read_text(encoding="utf-8"))["sections"]["hydration"])
    for word in ("buttermilk", "egg", "curd", "milk", "paneer", "peanut", "fish", "chicken", "coconut"):
        assert word not in generic.lower(), word
