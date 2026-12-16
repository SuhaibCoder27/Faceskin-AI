"""An experimental AI acne grade must not drive advice until the person accepts it."""
from modules import diet, skincare

SEVERE = {"available": True, "label": "severe", "uncertain": False, "confidence": 85,
          "needs_confirmation": True}


def test_unconfirmed_ai_grade_is_not_used_for_advice():
    routine = skincare.build_routine({"acne": SEVERE}, {})
    assert (routine["acne"], routine["acne_source"]) == ("unknown", "AI suggestion not yet confirmed")


def test_accepting_uses_the_ai_grade():
    routine = skincare.build_routine({"acne": SEVERE}, {"acne_ai": "accept"})
    assert (routine["acne"], routine["acne_source"]) == ("severe", "model prediction")


def test_rejecting_falls_back_to_the_persons_own_answer():
    routine = skincare.build_routine({"acne": SEVERE}, {"acne_ai": "reject", "acne_level": "mild"})
    assert (routine["acne"], routine["acne_source"]) == ("mild", "self-reported")


def test_own_answer_is_used_while_suggestion_is_unconfirmed():
    routine = skincare.build_routine({"acne": SEVERE}, {"acne_level": "moderate"})
    assert (routine["acne"], routine["acne_source"]) == ("moderate", "self-reported")


def test_self_reported_none_beats_an_accepted_ai_grade():
    routine = skincare.build_routine({"acne": SEVERE}, {"acne_ai": "accept", "acne_level": "none"})
    assert (routine["acne"], routine["acne_source"]) == ("none", "self-reported")


def test_diet_also_waits_for_confirmation():
    plan = diet.build_plan({"age": 22, "diet_type": "vegetarian"}, {"acne": SEVERE})
    assert "severe" not in " ".join(plan["notes"]).lower()


def test_skincare_page_offers_accept_or_reject(monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module, "current", lambda: {"analysis": {"acne": SEVERE, "skin_type": {"available": False}},
                                                        "profile": {}})
    app_module.app.config["TESTING"] = True
    page = app_module.app.test_client().get("/skincare").get_data(as_text=True)
    assert "Experimental AI suggestion" in page and 'value="accept"' in page and 'value="reject"' in page
    assert "not a diagnosis" in page
