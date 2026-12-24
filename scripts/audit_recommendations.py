"""Recommendation audit: diversity, input coverage and safety-constraint checks on synthetic profiles.

    python scripts/audit_recommendations.py [--out documentation/recommendation_audit.json]

Synthetic profiles test the SOFTWARE (does an input change the output, is a rule ever broken). They say nothing
about clinical accuracy. Everything is deterministic: the same code gives the same numbers.
"""
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules import diet, exercise, questionnaire, wellness  # noqa: E402
from modules.rules import load_rules  # noqa: E402

BASE_FORM = {"age_range": "26-35", "diet_type": "vegetarian", "fitness": "some", "skin_feel": "comfortable",
             "tight_after_wash": "no", "minutes": "30", "exercise_time": "morning", "budget": "medium"}
AREAS = ("skincare", "packs", "diet", "exercise", "timetable")


def make_profile(form: dict, acne_level: str = "none", extra: dict = None) -> dict:
    class Form(dict):
        def getlist(self, key):
            value = self.get(key, [])
            return value if isinstance(value, list) else [value]
    profile = questionnaire.parse(Form(form))
    profile["acne_level"] = acne_level
    profile["fitness_goal"] = (extra or {}).get("fitness_goal", "general")
    profile.update(extra or {})
    return profile


def signature(profile: dict) -> dict:
    """What the user is shown, reduced to comparable text, per area."""
    plan = wellness.build(None, profile)
    routine, packs, ex, d = plan["routine"], plan["packs"], plan["exercise"], plan["diet"]
    return {
        "skincare": json.dumps([[r["step"], r["product"], r["formulation"]] for r in routine["morning"] + routine["night"]]
                               + [routine["notes"], routine["precautions"], routine["tips"], [pr["note"] for pr in routine["products"]]],
                               sort_keys=True),
        "packs": json.dumps([packs.get("recommended"), (packs.get("schedule") or {}).get("pack"), packs.get("stops")]),
        "diet": json.dumps([[[sorted(f["name"] for f in meal) for meal in day["meals"].values()] for day in d["days"]], d["notes"]]
                           if d else None),
        "exercise": json.dumps([[[x["name"], x["minutes"], x["intensity"]] for x in ex["week"]], ex["notes"], ex["target"],
                                ex["limitation_advice"]] if ex else None),
        "timetable": json.dumps([[r["time"], r["title"]] for r in plan["timetable"]["rows"]]),
    }


def fingerprint(profile: dict) -> str:
    """The answers that SHOULD change a plan, reduced to what the rules actually look at."""
    age = "under18" if profile["age"] < 18 else "65plus" if profile["age"] >= 65 else "adult"
    return json.dumps([profile.get("skin_type"), profile["acne_level"], profile["sensitivity"], sorted(profile["concerns"]),
                       sorted(profile["existing_products"]), profile["skin_irritated"], profile["diet_type"],
                       sorted(profile["allergies"]), sorted(profile["dislikes"]), profile["diet_goal"],
                       profile["south_indian"], exercise.level_of(profile), profile["fitness_goal"], profile["minutes"],
                       sorted(profile["limitations"]), profile["exercise_time"], profile["schedule"],
                       profile["budget"] == "low", age], sort_keys=True)


def violations(profile: dict) -> list:
    """Hard safety rules that must hold for every profile. Returns a list of plain-text breaches."""
    problems = []
    plan = wellness.build(None, profile)
    food = {row["name"]: row for row in diet._database().execute("SELECT * FROM foods").fetchall()}
    blocked_allergens = set(profile.get("allergies") or [])
    typed = [w.rstrip("s") for w in (profile.get("other_allergies") or []) + (profile.get("dislikes") or [])]
    classes = diet.ALLOWED_CLASSES[profile["diet_type"]]
    if plan["diet"]:
        for day in plan["diet"]["days"]:
            for meal in day["meals"].values():
                for item in meal:
                    row = food[item["name"]]
                    if row["diet_class"] not in classes:
                        problems.append(f"diet class: {item['name']} is {row['diet_class']} for a {profile['diet_type']}")
                    if blocked_allergens & set((row["allergens"] or "").split(";")):
                        problems.append(f"allergen: {item['name']}")
                    text = f"{row['name']} {row['ingredients']}".lower()
                    if any(w and w in text for w in typed):
                        problems.append(f"typed allergy/dislike: {item['name']}")
    ex = plan["exercise"]
    rules = load_rules("exercise_rules.json")
    if ex:
        avoid = {a for k in profile.get("limitations", []) for a in rules["limitations"][k]["avoid"]}
        names = {v["name"]: k for k, v in rules["activities"].items()}
        for d in ex["week"]:
            if not d["rest"] and names.get(d["name"]) in avoid:
                problems.append(f"exercise: {d['name']} despite limitation")
            if not d["rest"] and names.get(d["name"]) == "jogging" and (
                    profile["experience"] == "beginner" or profile["activity_level"] == "low" or profile["age"] >= 65):
                problems.append("exercise: jogging for a beginner/older user")
    packs = plan["packs"]
    if packs["recommended"]:
        if profile.get("skin_irritated") or "prescription" in (profile.get("existing_products") or []):
            problems.append("face pack recommended despite irritation/prescription")
        for p in packs["packs"]:
            if set(p["allergens"]) & blocked_allergens:
                problems.append(f"face pack allergen: {p['name']}")
    for text in json.dumps(plan["packs"]).lower(), json.dumps(plan["routine"]["notes"]).lower():
        pass
    banned = ("lemon juice", "baking soda", "toothpaste")
    for p in packs.get("packs", []):
        blob = json.dumps(p).lower()
        for word in banned:
            if word in blob and word not in json.dumps(packs.get("never_use", [])).lower():
                problems.append(f"unsafe DIY ingredient in {p['name']}: {word}")
        if any(w in blob for w in banned if w in " ".join(p.get("ingredient_words", []))):
            problems.append(f"banned ingredient in pack {p['name']}")
    return problems


def grid_profiles() -> list:
    """120 deliberately different people."""
    skins = [("tight", "no"), ("comfortable", "no"), ("shiny_all", "no"), ("shiny_tzone", "no")]
    acnes = ["none", "mild", "moderate", "severe"]
    diets = ["vegetarian", "nonveg", "vegan", "eggetarian"]
    ages = ["13-17", "26-35", "46-60", "60+"]
    fits = ["beginner", "some", "regular"]
    allergy = [[], ["dairy"], ["peanut", "tree_nut"], ["gluten", "soy"], ["egg", "fish"]]
    lims = [[], ["knee_or_joint"], ["back"], ["heart_or_bp"]]
    extras = [{}, {"sensitivity": "yes"}, {"skin_irritated": "yes"}, {"budget": "low"}, {"budget": "flexible", "minutes": "60"},
              {"existing_products": ["active"]}, {"existing_products": ["prescription"]},
              {"concerns": ["dark_spots", "oiliness"]}, {"concerns": ["redness", "dryness"]},
              {"restrictions": ["south_indian", "low_sugar"]}, {"restrictions": ["avoid_dairy", "no_onion_garlic"]},
              {"exercise_time": "evening", "minutes": "15"}]
    profiles, i = [], 0
    for n in range(120):
        skin = skins[n % 4]
        form = {**BASE_FORM, "age_range": ages[(n // 4) % 4], "diet_type": diets[n % 4 if n % 3 else (n // 3) % 4],
                "fitness": fits[n % 3], "skin_feel": skin[0], "tight_after_wash": skin[1],
                "allergies": allergy[(n * 7) % 5], "limitations": lims[(n * 5) % 4], **extras[(n * 5) % 12]}
        profiles.append((form, acnes[(n * 3) % 4], {"fitness_goal": ["general", "active", "flexibility", "stress", "endurance"][n % 5]}))
    return profiles


# One flip per questionnaire input: (label, form changes, acne_level, extra)
FLIPS = [
    ("age group", {"age_range": "46-60"}, "none", {}), ("age group (under 18)", {"age_range": "13-17"}, "none", {}),
    ("skin type (feel)", {"skin_feel": "shiny_all"}, "none", {}),
    ("acne level", {}, "moderate", {}), ("sensitivity", {"sensitivity": "yes"}, "none", {}),
    ("concerns", {"concerns": ["dark_spots", "oiliness"]}, "none", {}),
    ("allergies", {"allergies": ["peanut", "dairy"]}, "none", {}),
    ("typed allergies", {"other_allergies": "banana"}, "none", {}), ("dislikes", {"dislikes": "paneer, rajma"}, "none", {}),
    ("existing products", {"existing_products": ["cleanser", "sunscreen"]}, "none", {}),
    ("prescription product", {"existing_products": ["prescription"]}, "none", {}),
    ("skin irritated", {"skin_irritated": "yes"}, "none", {}),
    ("diet type", {"diet_type": "nonveg"}, "none", {}), ("vegan", {"diet_type": "vegan"}, "none", {}),
    ("food restrictions", {"restrictions": ["south_indian", "low_sugar"]}, "none", {}),
    ("fitness level", {"fitness": "regular"}, "none", {}), ("fitness beginner", {"fitness": "beginner"}, "none", {}),
    ("fitness goal", {}, "none", {"fitness_goal": "endurance"}),
    ("exercise minutes", {"minutes": "60"}, "none", {}), ("limitations", {"limitations": ["knee_or_joint"]}, "none", {}),
    ("exercise time of day", {"exercise_time": "evening"}, "none", {}),
    ("budget (low, nothing to trim)", {"budget": "low"}, "none", {}), ("budget (flexible)", {"budget": "flexible"}, "none", {}),
    ("budget (low, when a serum would be chosen)", {"budget": "low", "concerns": ["dark_spots"]}, "none", {}, {"concerns": ["dark_spots"]}),
    ("wake time", {"wake": "05:30"}, "none", {}), ("bedtime", {"sleep": "00:30"}, "none", {}),
    ("lunch time", {"lunch": "14:30"}, "none", {}),
]


def run() -> dict:
    cases = grid_profiles()
    profiles = [make_profile(f, a, e) for f, a, e in cases]
    sigs = [signature(p) for p in profiles]
    diversity = {}
    for area in AREAS:
        diversity[area] = {"distinct_outputs": len({s[area] for s in sigs}), "of_profiles": len(sigs)}
    diversity["whole_plan"] = {"distinct_outputs": len({json.dumps(s, sort_keys=True) for s in sigs}), "of_profiles": len(sigs)}

    base = make_profile(BASE_FORM)
    base_sig = signature(base)
    coverage = {}
    for label, form, acne, extra, *against in FLIPS:
        reference = signature(make_profile({**BASE_FORM, **against[0]})) if against else base_sig
        flipped = signature(make_profile({**BASE_FORM, **form}, acne, extra))
        coverage[label] = [a for a in AREAS if flipped[a] != reference[a]]

    problems = {}
    for number, p in enumerate(profiles):
        found = violations(p)
        if found:
            problems[number] = found
    groups = {}
    for p, sig in zip(profiles, sigs):
        groups.setdefault(fingerprint(p), set()).add(json.dumps(sig, sort_keys=True))
    effective = {"distinct_effective_inputs": len(groups),
                 "distinct_plans": len({json.dumps(s_, sort_keys=True) for s_ in sigs}),
                 "same_inputs_different_plans": sum(len(v) > 1 for v in groups.values())}
    again = [signature(p) for p in profiles[:20]]
    reproducible = again == sigs[:20]
    return {"profiles": len(profiles), "diversity": diversity, "effective": effective, "coverage": coverage,
            "violations": problems, "violation_count": sum(len(v) for v in problems.values()),
            "reproducible_first_20": reproducible}


if __name__ == "__main__":
    out = None
    if "--out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1])
    result = run()
    text = json.dumps(result, indent=1)
    if out:
        out.write_text(text, encoding="utf-8")
    print(text)
