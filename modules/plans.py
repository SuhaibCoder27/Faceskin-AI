"""Saved seven-day wellness plans: creating, ticking items off, reviewing and renewing.

The plan content comes from modules.wellness.build (the recommendation engine is not changed). Day 1 is the
day the plan is created, in the user's own timezone; Day 7 is start + 6.
"""
import datetime as dt

from extensions import db
from models import (ActivityCompletionRecord, AnalysisSummary, DailyPlanActivity, NotificationPreference,
                    QuestionnaireResponse, UserProfile, WellnessPlan)
from modules import adapt, clock, reminders, session_store, wellness

PROFILE_KEYS_NOT_STORED = {"acne_ai", "skin_ai"}
EXTRA_DAILY = [
    ("hydration", "droplet-half", "Wellness", "Hydration",
     "Drink water regularly through the day. Have a glass with each meal."),
    ("sleep", "moon", "Wellness", "Sleep", "Keep a regular bedtime and wake-up time. Your times are in your timetable."),
]


class PlanError(Exception):
    pass


def preferences_for(user) -> NotificationPreference:
    prefs = user.preferences
    if prefs is None:
        prefs = NotificationPreference(user=user)
        db.session.add(prefs)
        db.session.flush()
    return prefs


def active_plan(user):
    """The user's current plan, or None. A plan stays 'active' until it is replaced or its review is finished."""
    return (WellnessPlan.query.filter_by(user_id=user.id, status="active")
            .order_by(WellnessPlan.id.desc()).first())


def day_number(plan, today: dt.date = None) -> int:
    """1 on the start date. Values above 7 mean the week is over; values below 1 mean it has not started."""
    today = today or clock.local_date(plan.timezone)
    return (today - plan.start_date).days + 1


def day_date(plan, n: int) -> dt.date:
    return plan.start_date + dt.timedelta(days=n - 1)


def _clean_profile(profile: dict) -> dict:
    return {k: v for k, v in profile.items() if k not in PROFILE_KEYS_NOT_STORED}


def saved_profile(user) -> dict:
    """The user's last saved answers (never the photo analysis), with the skin type and acne level of their latest plan."""
    if user.profile is None or not (user.profile.data or {}).get("questionnaire_done"):
        return {}
    data = {k: v for k, v in user.profile.data.items() if k not in PROFILE_KEYS_NOT_STORED}
    latest = (AnalysisSummary.query.filter_by(user_id=user.id).order_by(AnalysisSummary.id.desc()).first())
    if latest is not None:
        if latest.acne_level in ("none", "mild", "moderate", "severe", "very_severe"):
            data.setdefault("acne_level", latest.acne_level)
        if latest.skin_type in ("oily", "dry", "normal", "combination"):
            data.setdefault("skin_type", latest.skin_type)
    return data


def visitor_data(user, sid: str) -> dict:
    """This visitor's in-memory {'analysis', 'profile'}. A signed-in user whose memory is empty (new sign-in, server
    restart, timeout) gets their saved answers back from the database, so every page uses their own profile."""
    data = session_store.get(sid)
    if sid and user is not None and user.is_authenticated and not data["profile"].get("questionnaire_done"):
        saved = saved_profile(user)
        if saved:
            session_store.update(sid, profile=saved)
            data = session_store.get(sid)
    return data


def save_questionnaire(user, profile: dict) -> QuestionnaireResponse:
    """Keep the latest answers on the profile and a dated copy in the history."""
    data = _clean_profile(profile)
    row = QuestionnaireResponse(user_id=user.id, data=data)
    db.session.add(row)
    if user.profile is None:
        db.session.add(UserProfile(user=user, data=data))
    else:
        user.profile.data = data
    db.session.commit()
    return row


def latest_plan(user):
    return WellnessPlan.query.filter_by(user_id=user.id).order_by(WellnessPlan.id.desc()).first()


def adjusted_profile(user, profile: dict) -> tuple:
    """Profile for the NEXT plan after weekly feedback (gentler only). Returns (profile, adjustment sentences)."""
    last = latest_plan(user)
    feedback = ((last.summary or {}).get("feedback") if last else None) or {}
    if last is None or last.status == "replaced" and not feedback:
        return profile, []
    p = progress(last)
    unsuitable = [(a.kind, a.detail) for d in p["days"] for a in d["activities"] if a.id in p["unsuitable_ids"]]
    return adapt.adjust(profile, feedback, unsuitable)


def snapshot_of(built: dict) -> dict:
    """What the PDF needs, taken from the plan AS CREATED, so the report always matches what the person was shown."""
    routine, ex, dp = built["routine"], built["exercise"], built["diet"]
    return {
        "why": built["why"],
        "products": routine["products"], "products_note": routine["examples_note"],
        "precautions": list(routine["precautions"]) + list(routine["hygiene"]),
        "see_doctor": routine["see_doctor"], "dermatologist": routine["dermatologist"],
        "patch_test": built["packs"].get("patch_test"),
        "timetable": {"rows": built["timetable"]["rows"], "sleep_note": built["timetable"]["sleep_note"]},
        "exercise": None if not ex else {k: ex[k] for k in (
            "goal", "level", "minutes", "warm_up", "cool_down", "stop_signs", "recovery", "progression",
            "not_a_trainer", "target", "needs_clearance", "limitation_advice", "notes", "setting")},
        "diet": None if not dp else {"notes": dp["notes"], "warnings": dp["warnings"], "hydration": dp["hydration"]},
    }


def plan_details(plan) -> tuple:
    """(snapshot, rebuilt). Plans saved before snapshots existed are rebuilt from their saved answers (read only)."""
    stored = (plan.summary or {}).get("snapshot")
    if stored:
        return stored, False
    profile = dict(plan.questionnaire_snapshot or {})
    info = plan.skin_info or {}
    if info.get("skin_type") in ("oily", "dry", "normal", "combination"):
        profile["skin_type"] = info["skin_type"]
    if info.get("acne") in ("none", "mild", "moderate", "severe", "very_severe"):
        profile["acne_level"] = info["acne"]
    return snapshot_of(wellness.build(None, profile)), True


def create_plan(user, analysis, profile: dict, adjustments=None) -> WellnessPlan:
    """Build the plan from the engine and store it. Any earlier active plan is marked 'replaced'."""
    if not profile.get("questionnaire_done"):
        raise PlanError("Please answer the questionnaire first.")
    prefs = preferences_for(user)
    tz = prefs.timezone
    built = wellness.build(analysis, profile)
    routine = built["routine"]
    start = clock.local_date(tz)

    for old in WellnessPlan.query.filter_by(user_id=user.id, status="active").all():
        old.status = "replaced"
        reminders.cancel_for_plan(old.id)

    answers = save_questionnaire(user, profile)
    summary_row = AnalysisSummary(user_id=user.id, skin_type=routine["skin_type"],
                                  acne_level=routine["acne"], sensitivity="yes" if routine["sensitive"] else "no")
    db.session.add(summary_row)
    db.session.flush()
    skin_info = {"skin_type": routine["skin_type"], "skin_source": routine["skin_source"],
                 "acne": routine["acne"], "acne_source": routine["acne_source"],
                 "sensitive": routine["sensitive"]}
    plan = WellnessPlan(
        user_id=user.id, questionnaire_id=answers.id, analysis_id=summary_row.id, start_date=start,
        end_date=start + dt.timedelta(days=6), timezone=tz, status="active",
        questionnaire_snapshot=_clean_profile(profile), skin_info=skin_info,
        summary={"morning": [r["step"] for r in routine["morning"]], "night": [r["step"] for r in routine["night"]],
                 "face_pack": (built["packs"].get("schedule") or {}).get("pack") if built["packs"].get("recommended") else None,
                 "adjustments": list(adjustments or []), "snapshot": snapshot_of(built)})
    db.session.add(plan)
    db.session.flush()

    weekly = built["weekly"]                       # Monday-first; rotate so face-pack and rest days keep their weekday
    for n in range(1, 8):
        items = list(weekly[(start.weekday() + n - 1) % 7]["items"])
        for key, icon, kind, label, detail in EXTRA_DAILY:
            items.insert(len(items) - 1 if key == "sleep" else len(items), {"id": key, "icon": icon, "kind": kind,
                                                                            "label": label, "detail": detail})
        for pos, item in enumerate(items):
            db.session.add(DailyPlanActivity(plan_id=plan.id, day_number=n, position=pos,
                                             key=item["id"].split("-", 1)[-1] if "-" in item["id"] else item["id"],
                                             kind=item["kind"], icon=item["icon"], label=item["label"],
                                             detail=item["detail"]))
    db.session.flush()
    reminders.schedule_day7(plan)
    db.session.commit()
    return plan


# ---------------------------------------------------------------- progress
def progress(plan, today: dt.date = None) -> dict:
    """Completion figures. These measure how many plan items were ticked, not any change in the skin."""
    today_n = day_number(plan, today)
    marks = {c.activity_id: c.status for c in ActivityCompletionRecord.query.join(DailyPlanActivity)
             .filter(DailyPlanActivity.plan_id == plan.id)}
    done_ids = {i for i, status in marks.items() if status == "done"}
    skipped_ids = {i for i, status in marks.items() if status == "skipped"}
    unsuitable_ids = {i for i, status in marks.items() if status == "unsuitable"}
    days = []
    for n in range(1, 8):
        acts = [a for a in plan.activities if a.day_number == n]
        counted = [a for a in acts if a.id not in unsuitable_ids]      # "not suitable for me" never counts against the person
        done = sum(1 for a in counted if a.id in done_ids)
        days.append({"n": n, "date": day_date(plan, n), "activities": acts, "done_ids": done_ids,
                     "total": len(counted), "done": done,
                     "percent": round(100 * done / len(counted)) if counted else 0,
                     "is_today": n == today_n, "is_future": n > today_n})
    total, done = sum(d["total"] for d in days), sum(d["done"] for d in days)
    return {"days": days, "total": total, "done": done, "percent": round(100 * done / total) if total else 0,
            "today_n": today_n, "done_ids": done_ids, "skipped_ids": skipped_ids, "unsuitable_ids": unsuitable_ids,
            "finished": today_n >= 7, "pending": total - done}


STATES = ("done", "skipped", "unsuitable")


def set_state(user, activity_id: int, state):
    """Mark one item done, skipped or unsuitable (state=None clears it). Only the owner's own, started days."""
    activity = (DailyPlanActivity.query.join(WellnessPlan)
                .filter(DailyPlanActivity.id == activity_id, WellnessPlan.user_id == user.id).first())
    if activity is None:
        return None                                     # not found OR not theirs: same answer (no IDOR hint)
    plan = activity.plan
    if plan.status != "active":
        raise PlanError("This plan is closed, so its items can no longer be changed.")
    if activity.day_number > day_number(plan):
        raise PlanError("This day has not started yet.")
    if state is not None and state not in STATES:
        raise PlanError("Unknown choice.")
    existing = activity.completion
    if state is None:
        if existing is not None:
            db.session.delete(existing)
    elif existing is None:
        db.session.add(ActivityCompletionRecord(activity_id=activity.id, user_id=user.id, status=state))
    else:
        existing.status = state
        existing.completed_at = clock.utcnow()
    db.session.commit()
    return activity


def toggle_activity(user, activity_id: int, done: bool):
    """Tick or untick one item."""
    return set_state(user, activity_id, "done" if done else None)


def review(plan) -> dict:
    """Facts for the Day-7 review: what was done and what was left."""
    p = progress(plan)
    by_kind = {}
    for day in p["days"]:
        for a in day["activities"]:
            if a.id in p["unsuitable_ids"]:
                continue                                  # marked "not suitable for me": not counted against the person
            row = by_kind.setdefault(a.kind if a.kind != "Rest" else "Exercise", [0, 0])
            row[1] += 1
            row[0] += a.id in p["done_ids"]
    return {**p, "by_kind": by_kind, "skipped": len(p["skipped_ids"]), "unsuitable": len(p["unsuitable_ids"])}


def close_plan(plan, feedback: str = None, structured: dict = None) -> None:
    plan.status = "completed"
    plan.review_feedback = (feedback or "").strip()[:1000] or None
    if structured:
        plan.summary = {**(plan.summary or {}), "feedback": structured}
    reminders.cancel_for_plan(plan.id)
    db.session.commit()


def delete_account(user) -> None:
    """Remove the user and, through the cascades, every row that belongs to them."""
    reminders.cancel_for_user(user.id)
    db.session.delete(user)
    db.session.commit()
