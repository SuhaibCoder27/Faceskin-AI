"""Rule-based weekly activity plan, built only from what the user tells us."""
from modules.rules import load_rules

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
ACTIVITY_LEVELS = {"low": "Mostly sitting", "moderate": "Active some days", "high": "Active most days"}
EXPERIENCE = {"beginner": "Beginner", "intermediate": "Some experience", "advanced": "Experienced"}
INTENSITY = {"indoor_walk": "Light", "stretching": "Gentle", "breathing": "Gentle", "balance": "Gentle", "yoga": "Gentle",
             "walking": "Light", "bodyweight": "Moderate", "jogging": "Vigorous"}


def level_of(profile: dict) -> str:
    """gentle | moderate | advanced, from the person's own answers about how active they are."""
    if profile.get("experience") == "beginner" or profile.get("activity_level") == "low":
        return "gentle"
    if profile.get("activity_level") == "high":      # already active most days, and not a beginner
        return "advanced"
    return "moderate"


_SWAPPABLE = ("walking", "yoga", "stretching", "breathing")    # gentle days that can follow a preference
_STRENGTH_OR_CARDIO = ("bodyweight", "jogging")                # never swapped away: they carry the weekly targets


def _apply_preferences(keys: list, preferred: list, avoid: set, setting: str, notes: list) -> list:
    """Swap gentle days for activities the person likes, and walking for indoor walking at home.

    Strength and jogging days keep their place, so the weekly guideline targets are still met, and nothing
    in `avoid` (limitations, age, fitness level) can come back in through a preference.
    """
    keys = list(keys)
    wanted = [a for a in preferred if a in _SWAPPABLE and a not in avoid]
    if wanted:
        position = 0
        for i, key in enumerate(keys):
            if key in _SWAPPABLE and key not in wanted:
                if key == "walking" and keys.count("walking") <= 2 and "walking" not in avoid:
                    continue           # keep at least two walking days for the aerobic target
                keys[i] = wanted[position % len(wanted)]
                position += 1
    if "bodyweight" in preferred and "bodyweight" not in avoid and keys.count("bodyweight") < 3:
        for i, key in enumerate(keys):
            if key == "stretching":
                keys[i] = "bodyweight"
                break
    if "jogging" in preferred and "jogging" in avoid:
        notes.append("Jogging was not added because it does not suit your answers. Walking is used instead.")
    if setting == "home":
        keys = ["indoor_walk" if k == "walking" else k for k in keys]
    elif setting == "outdoor":
        keys = ["walking" if k == "indoor_walk" else k for k in keys]
    return keys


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
    setting = profile.get("exercise_setting") or "either"
    if setting == "home":
        avoid.add("jogging")             # jogging needs open ground
    plan_keys = _apply_preferences(plan_keys, profile.get("preferred_activities") or [], avoid, setting, notes)
    week = []
    for day, key in zip(DAYS, plan_keys):
        if key == "rest":
            week.append({"day": day, "name": "Rest day", "minutes": 0, "intensity": "Rest",
                         "how": "Rest, or take an easy stroll.", "rest": True})
            continue
        if key in avoid:
            key = "indoor_walk" if setting == "home" else "walking"
        activity = rules["activities"][key]
        warm, cool = (3, 3) if minutes <= 20 else (5, 5)
        week.append({"day": day, "name": activity["name"], "minutes": minutes,
                     "warm_up_minutes": warm, "main_minutes": minutes - warm - cool, "cool_down_minutes": cool,
                     "intensity": INTENSITY[key], "how": activity["how"], "tip": activity["beginner_tip"],
                     "setting": activity["setting"], "rest": False})

    if age_group == "older":
        notes.append("Add a few minutes of balance practice on 3 days: "
                     + rules["activities"]["balance"]["how"])

    return {
        "goal": goal["label"],
        "level": level,
        "minutes": minutes,
        "week": week,
        "total_minutes": sum(d["minutes"] for d in week),
        "setting": setting,
        "recovery": rules["recovery"],
        "progression": rules["progression"],
        "not_a_trainer": rules["not_a_trainer"],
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
