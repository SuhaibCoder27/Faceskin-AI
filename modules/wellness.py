"""Joins skincare, face packs, diet and exercise into one daily timetable and one weekly planner."""
from modules import diet, exercise, explain, facepacks, lifestyle, products, questionnaire
from modules.rules import load_rules

DAYS = exercise.DAYS
WELLNESS = ["Plan the week's meals and shopping", "5 to 10 minutes of quiet breathing",
            "Wash your pillowcase and towel", "Screen-free hour before bed",
            "Check expiry dates on skincare and sunscreen", "Drink a glass of water with every meal",
            "Rest and an easy stroll"]
MEAL_GUIDANCE = {
    "breakfast": ("Breakfast", "Protein and fibre together (for example idli with sambar, dal chilla, "
                  "or upma with vegetables) keep energy steadier than sugary foods alone.",
                  "Anchors your morning and is easy to make with vegetables.",
                  "Skip if it contains anything on your allergy list."),
    "mid_morning": ("Mid-morning snack", "A fruit, a handful of roasted chana or a small portion of nuts "
                    "bridges the gap to lunch.", "Prevents very long gaps between meals.",
                    "Nuts: leave out if you have a nut allergy. Keep portions small."),
    "lunch": ("Lunch", "Rice or roti with dal or curry and vegetables gives carbohydrate, protein and fibre.",
              "The main meal of the day in most Indian homes.", "Keep portions of fried foods small."),
    "snack": ("Evening snack", "Roasted or steamed snacks with some protein or fibre are better than "
              "deep-fried or very sweet ones.", "Stops you arriving very hungry at dinner.",
              "Check labels on packaged snacks for allergens."),
    "dinner": ("Dinner", "A lighter meal with vegetables and a protein source, eaten at least 2 hours "
               "before bed.", "Easier to digest before sleep.", "If you have diabetes or another "
               "condition, follow your doctor's or dietitian's meal advice."),
}
DIET_CAVEAT = ("Food choices support general health. No food treats acne or pigmentation, and nutrient "
               "deficiencies cannot be told from a face photo.")


def _minutes(text: str) -> int:
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)


def _clock(total: int) -> str:
    total %= 1440
    return f"{total // 60:02d}:{total % 60:02d}"


def schedule_of(profile: dict) -> dict:
    saved = (profile or {}).get("schedule") or {}
    return {key: saved.get(key, default) for key, _, default in questionnaire.SCHEDULE_FIELDS}


def sleep_hours(schedule: dict) -> float:
    return ((_minutes(schedule["wake"]) - _minutes(schedule["sleep"])) % 1440) / 60


BEFORE_MEAL, AFTER_MEAL = 30, 45      # minutes: finish exercise this long before a meal, start this long after


def _free(start: int, minutes: int, meal_times: list) -> bool:
    """True if an exercise window [start, start + minutes] keeps clear of every meal."""
    end = start + minutes
    return all(end <= meal - BEFORE_MEAL or start >= meal + AFTER_MEAL for meal in meal_times)


def place_exercise(s: dict, minutes: int, preferred: str):
    """Return (start, note). Tries the preferred half of the day, then the other, else None."""
    meals = [s["breakfast"], (s["breakfast"] + s["lunch"]) // 2 // 5 * 5, s["lunch"], s["snack"], s["dinner"]]
    morning = range(s["wake"] + 20, s["lunch"] - BEFORE_MEAL - minutes + 1, 5)
    evening_from = s["lunch"] + 90
    evening = sorted(range(evening_from, s["dinner"] - BEFORE_MEAL - minutes + 1, 5),
                     key=lambda t: abs(t - (s["snack"] + AFTER_MEAL)))
    order = [("morning", morning), ("evening", evening)]
    if preferred == "evening":
        order.reverse()
    for position, (name, candidates) in enumerate(order):
        for start in candidates:
            if _free(start, minutes, meals):
                note = None if position == 0 else (
                    f"Exercise was moved to the {name} because your meal times leave no gap in the "
                    f"{order[0][0]}.")
                return start, note
    return None, ("There is no gap between your meals long enough for a "
                  f"{minutes}-minute session. Choose a shorter session or move a meal time.")


def build_timetable(profile: dict, routine: dict, packs: dict, ex_plan) -> dict:
    s = {k: _minutes(v) for k, v in schedule_of(profile).items()}
    s["sleep"] = s["sleep"] if s["sleep"] > s["wake"] else s["sleep"] + 1440     # bedtime after midnight
    for key in ("breakfast", "lunch", "snack", "dinner"):
        s[key] = s[key] if s[key] >= s["wake"] else s[key] + 1440
    minutes = ex_plan["minutes"] if ex_plan else 0
    morning = ", ".join(r["step"].lower() for r in routine["morning"])
    night = ", ".join(r["step"].lower() for r in routine["night"])
    mid_morning = (s["breakfast"] + s["lunch"]) // 2 // 5 * 5
    notes = []

    items = [
        (s["wake"], "Wake up", "sun", "Drink a glass of water."),
        (s["wake"] + 5, "Morning wellness", "wind", "5 minutes of light stretching or slow breathing."),
        (s["breakfast"], "Breakfast", "cup-hot", "See your meal plan."),
        (mid_morning, "Mid-morning snack", "apple", "A fruit or a small snack."),
        (s["lunch"], "Lunch", "egg-fried", "See your meal plan."),
        (s["snack"], "Evening snack", "cup-straw", "See your meal plan."),
        (s["dinner"], "Dinner", "moon-stars", "Finish at least 2 hours before bed if you can."),
    ]
    skin_at = s["wake"] + 25
    if ex_plan:
        start, note = place_exercise(s, minutes, (profile or {}).get("exercise_time", "morning"))
        if note:
            notes.append(note)
        if start is not None:
            items.append((start, "Exercise", "bicycle",
                          f"{minutes} minutes. The activity for each day is in your weekly plan; skip on rest days."))
            items.append((start + minutes, "Cool down and wash up", "droplet-half",
                          "Cool down, drink water and rinse off sweat."))
            if start < s["lunch"]:                        # a morning session: skincare comes after washing up
                skin_at = max(skin_at, start + minutes + 20)
    items.append((skin_at, "Morning skincare", "brightness-high", morning.capitalize() + "."))

    night_at = max(s["sleep"] - 45, s["dinner"] + 30)     # not straight after dinner
    night_at = min(night_at, s["sleep"] - 10)
    wind_down = max(night_at + 10, s["sleep"] - 30)
    items.append((night_at, "Night skincare", "moon-stars", night.capitalize() + "."))
    items.append((min(wind_down, s["sleep"] - 5), "Wind down", "phone-flip", "Put screens away and dim the lights."))
    items.append((s["sleep"], "Bedtime", "moon", "Sleep."))
    if packs.get("recommended") and packs["schedule"]:
        items.append((max(night_at - 25, s["dinner"] + 20), "Optional face pack", "flower1",
                      packs["schedule"]["pack"] + " on " + " and ".join(packs["schedule"]["days"])
                      + " only, after cleansing. Patch test first."))
    items.sort(key=lambda row: (row[0], row[1] != "Optional face pack"))
    rows = [{"time": _clock(t), "title": title, "icon": icon, "detail": detail} for t, title, icon, detail in items]
    hours = sleep_hours(schedule_of(profile))
    age = (profile or {}).get("age")
    needed = 8 if age and age < 18 else 7
    note = (f"Your times leave about {hours:.1f} hours for sleep. "
            + ("That is below the {0} hours usually advised.".format(needed) if hours < needed
               else "That fits the usual advice."))
    return {"rows": rows, "sleep_note": note, "times": schedule_of(profile), "notes": notes}


def _names(day: dict, meal: str) -> str:
    return ", ".join(f["name"] for f in day["meals"][meal]) or "No safe option found"


def build_diet_view(profile: dict, analysis: dict):
    plan = diet.build_plan(profile, analysis)
    if not plan:
        return None
    alt = None
    if profile.get("diet_type") in ("nonveg", "eggetarian"):
        alt = diet.build_plan({**profile, "diet_type": "vegetarian"}, analysis)
    snacks = plan["alternatives"].get("snack", [])
    days = []
    for i, day in enumerate(plan["days"]):
        mid = [n for n in snacks if n not in [f["name"] for f in day["meals"]["snack"]]]
        veg = alt["days"][i] if alt else None
        days.append({
            "day": day["day"], "meals": day["meals"],
            "mid_morning": mid[i % len(mid)] if mid else "Seasonal fruit",
            "veg_alternative": {m: _names(veg, m) for m in ("lunch", "dinner")} if veg else None,
        })
    return {**plan, "days": days, "guidance": MEAL_GUIDANCE, "caveat": DIET_CAVEAT}


def exercise_details(ex_plan):
    if not ex_plan:
        return []
    rules = load_rules("exercise_rules.json")["activities"]
    extra = load_rules("exercise_details.json")["activities"]
    seen, rows = set(), []
    for day in ex_plan["week"]:
        if day["rest"]:
            continue
        name = next((k for k, v in rules.items() if v["name"] == day["name"]), None)
        if name is None or name in seen:
            continue
        seen.add(name)
        rows.append({"name": day["name"], "minutes": day["minutes"], "how": day["how"], "tip": day["tip"],
                     "warm_up_minutes": day["warm_up_minutes"], "cool_down_minutes": day["cool_down_minutes"],
                     "time": "Morning or evening",
                     "frequency": f"{sum(1 for d in ex_plan['week'] if d['name'] == day['name'])} day(s) a week",
                     **extra[name]})
    return rows


def build_weekly(routine: dict, packs: dict, diet_view, ex_plan) -> list:
    pack_days = set((packs.get("schedule") or {}).get("days", []))
    am = ", ".join(r["step"] for r in routine["morning"])
    pm = ", ".join(r["step"] for r in routine["night"])
    week = []
    for i, day in enumerate(DAYS):
        key = day[:3].lower()
        items = [{"id": f"{key}-am", "icon": "brightness-high", "kind": "Skincare", "label": "Morning skincare", "detail": am}]
        if diet_view:
            d = diet_view["days"][i]
            items += [
                {"id": f"{key}-bf", "icon": "cup-hot", "kind": "Meal", "label": "Breakfast", "detail": _names(d, "breakfast")},
                {"id": f"{key}-mm", "icon": "apple", "kind": "Meal", "label": "Mid-morning snack", "detail": d["mid_morning"]},
                {"id": f"{key}-ln", "icon": "egg-fried", "kind": "Meal", "label": "Lunch", "detail": _names(d, "lunch")},
                {"id": f"{key}-sn", "icon": "cup-straw", "kind": "Meal", "label": "Evening snack", "detail": _names(d, "snack")},
                {"id": f"{key}-dn", "icon": "moon-stars", "kind": "Meal", "label": "Dinner", "detail": _names(d, "dinner")},
            ]
        if ex_plan:
            e = ex_plan["week"][i]
            items.append({"id": f"{key}-ex", "icon": "bicycle", "kind": "Rest" if e["rest"] else "Exercise",
                          "label": "Rest day" if e["rest"] else e["name"],
                          "detail": e["how"] if e["rest"] else f"{e['minutes']} minutes. {e['how']}"})
        if day in pack_days:
            items.append({"id": f"{key}-fp", "icon": "flower1", "kind": "Optional", "label": "Face pack (optional)",
                          "detail": packs["schedule"]["pack"] + ". Patch test first."})
        items.append({"id": f"{key}-pm", "icon": "moon", "kind": "Skincare", "label": "Night skincare", "detail": pm})
        items.append({"id": f"{key}-wl", "icon": "heart", "kind": "Wellness", "label": "Wellness", "detail": WELLNESS[i]})
        week.append({"day": day, "key": key, "items": items})
    return week


def build(analysis: dict, profile: dict) -> dict:
    profile = profile or {}
    routine = products.build(analysis, profile)
    packs = facepacks.build(analysis, profile)
    ex_plan = exercise.build_plan(profile)
    diet_view = build_diet_view(profile, analysis) if profile.get("diet_type") and profile.get("age") else None
    return {
        "ready": bool(profile.get("questionnaire_done")),
        "routine": routine, "packs": packs, "diet": diet_view, "exercise": ex_plan,
        "exercise_details": exercise_details(ex_plan),
        "timetable": build_timetable(profile, routine, packs, ex_plan),
        "weekly": build_weekly(routine, packs, diet_view, ex_plan),
        "guidance": lifestyle.build_guidance(profile),
        "why": explain.build(profile, routine, packs, diet_view, ex_plan),
    }
