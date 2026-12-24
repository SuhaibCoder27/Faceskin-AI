"""Recommendation engine: diversity, input coverage, safety rules, explanations, feedback adaptation, account isolation.

These are SOFTWARE tests on synthetic profiles. They show that inputs change the output and that safety rules hold.
They are not evidence of clinical accuracy.
"""
import re
import sys
from pathlib import Path

import pytest

import config
from extensions import db
from models import ActivityCompletionRecord, DailyPlanActivity, WellnessPlan
from modules import adapt, exercise, explain, plans, wellness

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_recommendations as audit  # noqa: E402
from test_accounts import ANSWERS, Browser, make_plan, user_of  # noqa: E402,F401


@pytest.fixture(scope="module")
def report():
    return audit.run()


# ---------------------------------------------------------------- 120 synthetic profiles
def test_120_profiles_break_no_safety_rule(report):
    assert report["profiles"] >= 100
    assert report["violations"] == {}, report["violations"]


def test_identical_profiles_get_identical_plans(report):
    assert report["reproducible_first_20"] is True
    a, b = audit.make_profile(audit.BASE_FORM), audit.make_profile(audit.BASE_FORM)
    assert audit.signature(a) == audit.signature(b)


def test_materially_different_profiles_get_different_plans(report):
    d, e = report["diversity"], report["effective"]
    assert e["same_inputs_different_plans"] == 0                       # same effective answers -> same plan
    assert e["distinct_plans"] == e["distinct_effective_inputs"]       # different effective answers -> different plan
    assert d["skincare"]["distinct_outputs"] >= 30
    assert d["diet"]["distinct_outputs"] >= 60
    assert d["exercise"]["distinct_outputs"] >= 20


@pytest.mark.parametrize("flip, area", [
    ("skin type (feel)", "skincare"), ("acne level", "skincare"), ("sensitivity", "skincare"),
    ("concerns", "skincare"), ("allergies", "diet"), ("dislikes", "diet"), ("diet type", "diet"),
    ("food restrictions", "diet"), ("fitness beginner", "exercise"), ("fitness level", "exercise"),
    ("fitness goal", "exercise"), ("exercise minutes", "exercise"), ("limitations", "exercise"),
    ("skin irritated", "packs"), ("exercise time of day", "timetable"), ("wake time", "timetable"),
])
def test_each_input_changes_the_part_it_should(report, flip, area):
    assert area in report["coverage"][flip], report["coverage"][flip]


def test_age_no_longer_shuffles_the_diet_for_no_reason():
    """Age used to be part of the random seed, so two adults of different ages got differently ordered weeks."""
    a = audit.signature(audit.make_profile({**audit.BASE_FORM, "age_range": "26-35"}))
    b = audit.signature(audit.make_profile({**audit.BASE_FORM, "age_range": "36-45"}))
    assert a["diet"] == b["diet"]


def test_the_week_has_meal_variety():
    plan = wellness.build(None, audit.make_profile(audit.BASE_FORM))
    mains = [tuple(f["name"] for f in day["meals"]["lunch"]) for day in plan["diet"]["days"]]
    assert len(set(mains)) >= 5, mains                      # lunch is not the same every day
    breakfasts = [tuple(f["name"] for f in day["meals"]["breakfast"]) for day in plan["diet"]["days"]]
    assert len(set(breakfasts)) >= 4


# ---------------------------------------------------------------- exercise tiers
BASE = {"age": 30, "fitness_goal": "general", "minutes": 45, "limitations": []}


def test_beginner_gets_gentle_plan_with_two_rest_days_and_no_jogging():
    plan = exercise.build_plan({**BASE, "activity_level": "low", "experience": "beginner"})
    assert plan["level"] == "gentle" and sum(d["rest"] for d in plan["week"]) == 2
    assert "Jogging" not in {d["name"] for d in plan["week"]} and plan["minutes"] <= 30
    assert all(d["intensity"] in ("Gentle", "Light", "Moderate", "Rest") for d in plan["week"])


def test_jogging_is_only_for_people_active_most_days():
    some = exercise.build_plan({**BASE, "fitness_goal": "endurance", "activity_level": "moderate", "experience": "intermediate"})
    regular = exercise.build_plan({**BASE, "fitness_goal": "endurance", "activity_level": "high", "experience": "intermediate"})
    assert "Jogging" not in {d["name"] for d in some["week"]}
    assert "Jogging" in {d["name"] for d in regular["week"]}


def test_older_and_teen_users_do_not_get_jogging():
    for age in (15, 66):
        plan = exercise.build_plan({**BASE, "age": age, "fitness_goal": "endurance", "activity_level": "high", "experience": "advanced"})
        assert "Jogging" not in {d["name"] for d in plan["week"]}


# ---------------------------------------------------------------- explanations
def test_explanations_describe_only_rules_that_fired():
    plain = wellness.build(None, audit.make_profile(audit.BASE_FORM))["why"]
    assert not any("sensitive" in s for s in plain["reasons"]["Skincare"])
    sensitive = wellness.build(None, audit.make_profile({**audit.BASE_FORM, "sensitivity": "yes"}))["why"]
    assert any("sensitive" in s for s in sensitive["reasons"]["Skincare"])
    labels = {row["label"] for row in sensitive["inputs"]}
    assert "Sensitive skin" in labels and "Diet type" in labels
    allergic = wellness.build(None, audit.make_profile({**audit.BASE_FORM, "allergies": ["peanut"]}))["why"]
    assert "Allergies" in {row["label"] for row in allergic["inputs"]}
    assert "Allergies" not in {row["label"] for row in plain["inputs"]}


def test_every_explained_area_is_a_known_area():
    why = wellness.build(None, audit.make_profile(audit.BASE_FORM))["why"]
    assert set(why["reasons"]) <= set(explain.AREAS)
    assert why["not_used"]


def test_plan_page_shows_why_and_a_way_to_update(account_env):
    from app import app
    client = app.test_client()
    from conftest import sign_in
    sign_in(client)
    with client.session_transaction() as s:
        s["csrf"] = "t"
    client.post("/questions", data={**ANSWERS, "csrf_token": "t"})
    html = client.get("/my-plan").get_data(as_text=True)
    assert 'id="why"' in html and "Why this plan" in html and "Update my answers and regenerate" in html


# ---------------------------------------------------------------- weekly feedback
def test_feedback_only_makes_things_gentler():
    profile = audit.make_profile({**audit.BASE_FORM, "fitness": "regular", "minutes": "45"})
    easy, notes = adapt.adjust(profile, {"exercise": "too_easy"}, [])
    assert easy["minutes"] == profile["minutes"] and easy["experience"] == profile["experience"]
    assert any("never raised" in n for n in notes)
    hard, _ = adapt.adjust(profile, {"exercise": "too_hard"}, [])
    assert hard["minutes"] < profile["minutes"] and hard["experience"] == "beginner"
    short, _ = adapt.adjust(profile, {"time": "less"}, [])
    assert short["minutes"] <= 20


def test_irritation_and_dislikes_are_applied_conservatively():
    profile = audit.make_profile(audit.BASE_FORM)
    new, notes = adapt.adjust(profile, {"irritation": "significant", "skin": "worse", "disliked_foods": ["paneer"]},
                              [("Meal", "Idli, Sambar")])
    assert new["sensitivity"] == "yes" and new["skin_irritated"] is True
    assert {"paneer", "idli", "sambar"} <= set(new["dislikes"])
    assert any("dermatologist" in n for n in notes)
    plan = wellness.build(None, new)
    assert not plan["packs"]["recommended"]
    names = {f["name"].lower() for day in plan["diet"]["days"] for meal in day["meals"].values() for f in meal}
    assert not any("idli" in n or "paneer" in n for n in names)


def test_feedback_form_ignores_unknown_values():
    parsed = adapt.parse_feedback({"irritation": "extreme", "exercise": "too_hard", "disliked_foods": "Paneer; Rajma, "})
    assert parsed == {"exercise": "too_hard", "disliked_foods": ["paneer", "rajma"]}


# ---------------------------------------------------------------- accounts, marking and isolation
@pytest.fixture
def web(account_env):
    return Browser(account_env)


def test_signed_in_user_gets_saved_answers_back_after_a_restart(web):
    from modules import session_store
    make_plan(web, **{"email": "ana@example.com"})
    session_store._store.clear()                       # a server restart or timeout wipes the in-memory answers
    page = web.get("/my-plan").get_data(as_text=True)
    assert "Answer a few questions first" not in page and 'id="why"' in page


def test_other_account_never_sees_these_answers(web):
    from modules import session_store
    make_plan(web, **{"email": "ana@example.com"})
    other = Browser(web.app)
    other.register(email="bo@example.com", name="Bo Rao")
    other.verify("bo@example.com")
    session_store._store.clear()
    page = other.get("/my-plan").get_data(as_text=True)
    assert "Answer a few questions first" in page


def test_skip_and_not_suitable_are_saved_and_not_counted_against_the_user(web):
    plan_id = make_plan(web)
    with web.app.app_context():
        acts = DailyPlanActivity.query.filter_by(plan_id=plan_id, day_number=1).order_by(DailyPlanActivity.position).all()
        skip, bad, tick = acts[0].id, acts[1].id, acts[2].id
        total_before = plans.progress(db.session.get(WellnessPlan, plan_id))["days"][0]["total"]
    for aid, state in ((skip, "skipped"), (bad, "unsuitable")):
        assert web.post(f"/plan/activity/{aid}", {"state": state}).status_code == 302
    web.post(f"/plan/activity/{tick}", {"done": "1"})
    with web.app.app_context():
        p = plans.progress(db.session.get(WellnessPlan, plan_id))
        assert skip in p["skipped_ids"] and bad in p["unsuitable_ids"] and tick in p["done_ids"]
        assert p["days"][0]["total"] == total_before - 1          # "not suitable" is left out of the total
        assert plans.review(db.session.get(WellnessPlan, plan_id))["unsuitable"] == 1
    web.post(f"/plan/activity/{skip}", {"state": "clear"})
    with web.app.app_context():
        assert ActivityCompletionRecord.query.filter_by(activity_id=skip).count() == 0


def test_nobody_can_mark_another_users_item(web):
    plan_id = make_plan(web)
    with web.app.app_context():
        aid = DailyPlanActivity.query.filter_by(plan_id=plan_id).first().id
    other = Browser(web.app)
    other.register(email="bo@example.com", name="Bo Rao")
    other.verify("bo@example.com")
    assert other.post(f"/plan/activity/{aid}", {"state": "skipped"}).status_code == 404
    with web.app.app_context():
        assert ActivityCompletionRecord.query.count() == 0


def test_review_feedback_shapes_the_next_plan_gently(web):
    plan_id = make_plan(web)
    web.post(f"/plan/{plan_id}/review", {"irritation": "mild", "exercise": "too_easy", "disliked_foods": "poha"})
    web.post("/plan/next", {"confirm": "yes"})
    with web.app.app_context():
        newest = plans.latest_plan(user_of())
        assert newest.id != plan_id
        notes = " ".join(newest.summary["adjustments"])
        assert "sensitive" in notes and "poha" in notes and "never raised" in notes
        names = {a.detail.lower() for a in newest.activities if a.kind == "Meal"}
        assert not any("poha" in n for n in names)
        old = db.session.get(WellnessPlan, plan_id)
        assert old.summary["feedback"]["irritation"] == "mild"


def test_migration_adds_the_status_column_without_touching_rows(tmp_path):
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    engine = sa.create_engine("sqlite:///" + (tmp_path / "old.db").as_posix())
    with engine.begin() as conn:
        conn.execute(sa.text("CREATE TABLE activity_completion_records (id INTEGER PRIMARY KEY, activity_id INTEGER, user_id INTEGER, completed_at DATETIME)"))
        conn.execute(sa.text("INSERT INTO activity_completion_records VALUES (1, 5, 2, '2026-12-20 10:00:00')"))
        import importlib.util
        spec = importlib.util.spec_from_file_location("mig", Path(config.BASE_DIR) / "migrations" / "versions" / "a1c4e7b90f21_activity_status.py")
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        with Operations.context(MigrationContext.configure(conn)):
            mod.upgrade()
        row = conn.execute(sa.text("SELECT id, activity_id, status FROM activity_completion_records")).one()
    assert tuple(row) == (1, 5, "done")                  # old rows keep meaning "done"


# ---------------------------------------------------------------- scanning sound
JS = (Path(config.BASE_DIR) / "static" / "js" / "scan-audio.js").read_text(encoding="utf-8")
APP_JS = (Path(config.BASE_DIR) / "static" / "js" / "app.js").read_text(encoding="utf-8")


def test_scan_sound_is_local_quiet_and_released():
    assert "AudioContext" in JS and "http" not in JS and "new Audio(" not in JS      # generated locally, no files or services
    assert float(re.search(r"VOLUME = ([0-9.]+)", JS).group(1)) <= 0.15
    assert "linearRampToValueAtTime" in JS and "ctx.close()" in JS                   # fades, and the context is released
    assert "if (run ||" in JS                                                        # a second start cannot overlap
    assert "prefers-reduced-motion" in JS and "fs-scan-sound" in JS                  # preference saved, motion respected


def test_sound_starts_only_from_the_analyse_click_and_stops_on_every_outcome():
    send = APP_JS[APP_JS.index("function sendPhoto"):APP_JS.index("function showErrors")]
    assert send.count("ScanAudio.start()") == 1 and "ScanAudio.stop()" in send and "ScanAudio.complete()" in send
    assert "onabort" in send and "onerror" in send                                    # cancel and failure both stop it
    assert "ScanAudio.start" not in APP_JS.replace(send, "")                          # nowhere else (not on page load)


@pytest.mark.parametrize("page", ["/upload", "/scanner"])
def test_scanning_pages_have_the_sound_button_and_cancel(account_env, page):
    from conftest import sign_in
    client = sign_in(account_env.test_client())
    html = client.get(page).get_data(as_text=True)
    assert 'id="scan-sound"' in html and 'aria-pressed' in html and "scan-audio.js" in html and "data-cancel-scan" in html
