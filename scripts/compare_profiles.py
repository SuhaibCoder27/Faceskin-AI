"""Print a compact plan summary for 10 deliberately different synthetic people (software check, not clinical).

    python scripts/compare_profiles.py [PROJECT_ROOT]      # run from any copy of the project, e.g. an older commit
"""
import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from modules import questionnaire, wellness  # noqa: E402

BASE = {"age_range": "26-35", "diet_type": "vegetarian", "fitness": "some", "skin_feel": "comfortable", "tight_after_wash": "no",
        "minutes": "30", "exercise_time": "morning", "budget": "medium"}
PEOPLE = [
    ("A. Teen, oily, mild acne, vegetarian, beginner", {"age_range": "13-17", "skin_feel": "shiny_all", "fitness": "beginner"}, "mild"),
    ("B. Adult, dry, sensitive, vegan, peanut + soy allergy", {"skin_feel": "tight", "sensitivity": "yes", "diet_type": "vegan", "allergies": ["peanut", "soy"]}, "none"),
    ("C. Adult, combination, moderate acne, non-veg, regular exerciser", {"skin_feel": "shiny_tzone", "diet_type": "nonveg", "fitness": "regular", "minutes": "45"}, "moderate"),
    ("D. 60+, normal skin, knee problem, vegetarian", {"age_range": "60+", "limitations": ["knee_or_joint"], "fitness": "beginner"}, "none"),
    ("E. Adult, oily, severe acne, prescription cream", {"skin_feel": "shiny_all", "existing_products": ["prescription"]}, "severe"),
    ("F. Adult, dry, low budget, south-Indian food, 15 min", {"skin_feel": "tight", "budget": "low", "restrictions": ["south_indian"], "minutes": "15"}, "none"),
    ("G. Adult, combination, dairy + gluten allergy, evening exercise", {"skin_feel": "shiny_tzone", "allergies": ["dairy", "gluten"], "exercise_time": "evening"}, "none"),
    ("H. Adult, normal, irritated skin now, heart/BP limitation", {"skin_irritated": "yes", "limitations": ["heart_or_bp"]}, "none"),
    ("I. Adult, oily, dark spots, uses serum already, eggetarian", {"skin_feel": "shiny_all", "concerns": ["dark_spots", "oiliness"], "existing_products": ["active"], "diet_type": "eggetarian"}, "none"),
    ("J. 46-60, dry, redness, no onion/garlic, low sugar, late sleeper", {"age_range": "46-60", "skin_feel": "tight", "concerns": ["redness"], "restrictions": ["no_onion_garlic", "low_sugar"], "sleep": "00:30", "wake": "07:30"}, "none"),
]


class Form(dict):
    def getlist(self, key):
        value = self.get(key, [])
        return value if isinstance(value, list) else [value]


out = []
for label, change, acne in PEOPLE:
    profile = questionnaire.parse(Form({**BASE, **change}))
    profile["acne_level"] = acne
    plan = wellness.build(None, profile)
    r, ex, d = plan["routine"], plan["exercise"], plan["diet"]
    out.append({
        "person": label, "skin": r["skin_type"], "acne": r["acne"],
        "morning": [x["step"] + ": " + x["product"] for x in r["morning"]], "night": [x["step"] for x in r["night"]],
        "serum": next((p["name"] for p in r["products"] if p["kind"] == "optional"), None),
        "face_pack": (plan["packs"].get("schedule") or {}).get("pack") if plan["packs"]["recommended"] else "none: " + "; ".join(plan["packs"].get("stops") or ["no suitable pack"])[:70],
        "mon_tue_wed": [[m[0]["name"] if m else "-" for m in (day["meals"]["breakfast"], day["meals"]["lunch"], day["meals"]["dinner"])] for day in d["days"][:3]],
        "exercise": [(x["name"] + (" " + str(x["minutes"]) if x["minutes"] else "")) for x in ex["week"]],
        "timetable_exercise": next((r_["time"] for r_ in plan["timetable"]["rows"] if r_["title"] == "Exercise"), None),
    })
print(json.dumps(out, indent=1, ensure_ascii=False))
