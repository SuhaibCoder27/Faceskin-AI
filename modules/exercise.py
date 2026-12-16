"""Rule-based weekly activity plan, built only from what the user tells us."""
from modules.rules import load_rules

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
ACTIVITY_LEVELS = {"low": "Mostly sitting", "moderate": "Active some days", "high": "Active most days"}
EXPERIENCE = {"beginner": "Beginner", "intermediate": "Some experience", "advanced": "Experienced"}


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
    beginner = profile["experience"] == "beginner" or profile["activity_level"] == "low"

    # Time per session: what the user has, capped while they are starting out.
    minutes = profile["minutes"]
    if beginner:
        minutes = min(minutes, 30)
    if any(l.get("clearance") for l in limitations):
        minutes = min(minutes, 20)

    avoid = {activity for l in limitations for activity in l["avoid"]}
    notes = []
    if age_group == "older" or beginner:
        avoid.add("jogging")
        if beginner:
            notes.append("Start gently. Add about 5 minutes per session every week or two.")

    week = []
    for day, key in zip(DAYS, goal["week"]):
        if key == "rest":
            week.append({"day": day, "name": "Rest day", "minutes": 0,
                         "how": "Rest, or take an easy stroll.", "rest": True})
            continue
        if key in avoid:
            key = "walking"
        activity = rules["activities"][key]
        week.append({"day": day, "name": activity["name"], "minutes": minutes,
                     "how": activity["how"], "rest": False})

    if age_group == "older":
        notes.append("Add a few minutes of balance practice on 3 days: "
                     + rules["activities"]["balance"]["how"])

    return {
        "goal": goal["label"],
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
