"""Rule-based weekly activity plan, built only from what the user tells us."""
from modules.rules import load_rules

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
ACTIVITY_LEVELS = {"low": "Mostly sitting", "moderate": "Active some days", "high": "Active most days"}
EXPERIENCE = {"beginner": "Beginner", "intermediate": "Some experience", "advanced": "Experienced"}
INTENSITY = {"stretching": "Gentle", "breathing": "Gentle", "balance": "Gentle", "yoga": "Gentle",
             "walking": "Light", "bodyweight": "Moderate", "jogging": "Vigorous"}


def level_of(profile: dict) -> str:
    """gentle | moderate | advanced, from the person's own answers about how active they are."""
    if profile.get("experience") == "beginner" or profile.get("activity_level") == "low":
        return "gentle"
    if profile.get("activity_level") == "high":      # already active most days, and not a beginner
        return "advanced"
    return "moderate"


def build_plan(profile: dict):
    """Return None until the required answers have been given."""
    required = ("age", "fitness_goal", "minutes", "activity_level", "experience")
    if not profile or any(not profile.get(k) for k in required):
        return None

    rules = load_rules("exercise_rules.json")
    age = profile["age"]
    goal = rules["goals"][profile["fitness_goal"]]
    limitations = [rules["limitations"][k] for k in profile.get("limitations", [])
                   if k in rules["limitations"]]
    age_group = "child" if age < 18 else "older" if age >= 65 else "adult"
    level = level_of(profile)
    beginner = level == "gentle"

    # Time per session: what the user has, capped while they are starting out.
    minutes = profile["minutes"]
    if beginner:
        minutes = min(minutes, 30)
    if any(l.get("clearance") for l in limitations):
        minutes = min(minutes, 20)

    avoid = {activity for l in limitations for activity in l["avoid"]}
    notes = []
    # Jogging is only for people who are already regularly active and have no reason to avoid it.
    if age_group != "adult" or level != "advanced":
        avoid.add("jogging")
    if beginner:
        notes.append("Start gently. Add about 5 minutes per session every week or two.")

    plan_keys = list(goal["week"])
    if beginner:
        plan_keys[3] = "rest"            # a gentle start: two rest days a week instead of one
    week = []
    for day, key in zip(DAYS, plan_keys):
        if key == "rest":
            week.append({"day": day, "name": "Rest day", "minutes": 0, "intensity": "Rest",
                         "how": "Rest, or take an easy stroll.", "rest": True})
            continue
        if key in avoid:
            key = "walking"
        activity = rules["activities"][key]
        week.append({"day": day, "name": activity["name"], "minutes": minutes,
                     "intensity": INTENSITY[key], "how": activity["how"], "rest": False})

    if age_group == "older":
        notes.append("Add a few minutes of balance practice on 3 days: "
                     + rules["activities"]["balance"]["how"])

    return {
        "goal": goal["label"],
        "level": level,
        "minutes": minutes,
        "week": week,
        "total_minutes": sum(d["minutes"] for d in week),
        "warm_up": rules["warm_up"],
        "cool_down": rules["cool_down"],
        "target": rules["targets"][age_group],
        "source": rules["source"],
        "notes": notes,
        "limitation_advice": [f"{l['label']}: {l['advice']}" for l in limitations],
        "needs_clearance": any(l.get("clearance") for l in limitations),
        "stop_signs": rules["stop_signs"],
        "validation_status": rules["validation_status"],
    }
