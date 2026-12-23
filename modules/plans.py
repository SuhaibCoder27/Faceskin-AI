"""Saved seven-day wellness plans: creating, ticking items off, reviewing and renewing.

The plan content comes from modules.wellness.build (the recommendation engine is not changed). Day 1 is the
day the plan is created, in the user's own timezone; Day 7 is start + 6.
"""
import datetime as dt

from extensions import db
from models import (ActivityCompletionRecord, AnalysisSummary, DailyPlanActivity, NotificationPreference,
                    QuestionnaireResponse, UserProfile, WellnessPlan)
from modules import clock, reminders, wellness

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


def create_plan(user, analysis, profile: dict) -> WellnessPlan:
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
                 "face_pack": (built["packs"].get("schedule") or {}).get("pack") if built["packs"].get("recommended") else None})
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
    done_ids = {c.activity_id for c in ActivityCompletionRecord.query.join(DailyPlanActivity)
                .filter(DailyPlanActivity.plan_id == plan.id)}
    days = []
    for n in range(1, 8):
        acts = [a for a in plan.activities if a.day_number == n]
        done = sum(1 for a in acts if a.id in done_ids)
        days.append({"n": n, "date": day_date(plan, n), "activities": acts, "done_ids": done_ids,
                     "total": len(acts), "done": done, "percent": round(100 * done / len(acts)) if acts else 0,
                     "is_today": n == today_n, "is_future": n > today_n})
    total, done = sum(d["total"] for d in days), sum(d["done"] for d in days)
    return {"days": days, "total": total, "done": done, "percent": round(100 * done / total) if total else 0,
            "today_n": today_n, "done_ids": done_ids, "finished": today_n >= 7,
            "pending": total - done}


def toggle_activity(user, activity_id: int, done: bool) -> DailyPlanActivity:
    """Tick or untick one item. Only the owner's own, started days may be changed."""
    activity = (DailyPlanActivity.query.join(WellnessPlan)
                .filter(DailyPlanActivity.id == activity_id, WellnessPlan.user_id == user.id).first())
    if activity is None:
        return None                                     # not found OR not theirs: same answer (no IDOR hint)
    plan = activity.plan
    if plan.status != "active":
        raise PlanError("This plan is closed, so its items can no longer be changed.")
    if activity.day_number > day_number(plan):
        raise PlanError("This day has not started yet.")
    existing = activity.completion
    if done and existing is None:
        db.session.add(ActivityCompletionRecord(activity_id=activity.id, user_id=user.id))
    elif not done and existing is not None:
        db.session.delete(existing)
    db.session.commit()
    return activity


def review(plan) -> dict:
    """Facts for the Day-7 review: what was done and what was left."""
    p = progress(plan)
    by_kind = {}
    for day in p["days"]:
        for a in day["activities"]:
            row = by_kind.setdefault(a.kind if a.kind != "Rest" else "Exercise", [0, 0])
            row[1] += 1
            row[0] += a.id in p["done_ids"]
    return {**p, "by_kind": by_kind}


def close_plan(plan, feedback: str = None) -> None:
    plan.status = "completed"
    plan.review_feedback = (feedback or "").strip()[:1000] or None
    reminders.cancel_for_plan(plan.id)
    db.session.commit()


def delete_account(user) -> None:
    """Remove the user and, through the cascades, every row that belongs to them."""
    reminders.cancel_for_user(user.id)
    db.session.delete(user)
    db.session.commit()
