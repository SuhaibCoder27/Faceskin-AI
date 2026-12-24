"""Seven-day meal plan from verified food data, filtered by diet and allergies.

The food table lives in data/food_data.csv and is loaded into SQLite.
This is general wellness guidance, not medical nutrition therapy.
"""
import csv
import random
import sqlite3

import config
from modules.rules import load_rules
from modules.skincare import resolve_condition

ACNE_PRESENT = ("mild", "moderate", "severe", "very_severe")
DIET_TYPES = {"vegetarian": "Vegetarian", "nonveg": "Non-vegetarian",
              "vegan": "Vegan", "eggetarian": "Eggetarian"}
ALLOWED_CLASSES = {
    "vegan": ("vegan",),
    "vegetarian": ("vegan", "vegetarian"),
    "eggetarian": ("vegan", "vegetarian", "egg"),
    "nonveg": ("vegan", "vegetarian", "egg", "nonveg"),
}
# goal -> (label, column, True if higher is better)
GOALS = {
    "balanced": "Balanced meals",
    "fibre": "More fibre",
    "protein": "More protein",
    "low_sugar": "Less free sugar",
}
GOAL_SORT = {"fibre": ("serving_fibre_g", True), "protein": ("serving_protein_g", True),
             "low_sugar": ("serving_freesugar_g", False)}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MEALS = ["breakfast", "lunch", "snack", "dinner"]

HYDRATION = [
    "Drink water through the day; pale yellow urine is a simple guide.",
    "Prefer plain water or lemon water over sugary drinks.",
    "Drink extra in hot weather and around exercise.",
]
BALANCE = "A balanced plate: about half vegetables and fruit, a quarter grains and a quarter protein foods."


def allergen_labels() -> dict:
    return {k: v["label"] for k, v in load_rules("food_rules.json")["allergens"].items()}


def data_available() -> bool:
    return config.FOOD_CSV.exists()


def gi_values() -> dict:
    """GI values the team added, each with a source and permission to use it.

    A row without both is ignored. The file is empty by default.
    """
    if not config.GI_CSV.exists():
        return {}
    values = {}
    with open(config.GI_CSV, encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            try:
                gi = float(row["gi"])
            except (KeyError, TypeError, ValueError):
                continue
            documented = (row.get("source") or "").strip() and (row.get("licence") or "").strip()
            if documented and 0 < gi <= 110:
                values[(row.get("food_code") or "").strip()] = gi
    return values


def glycaemic_load(food: dict, gi):
    """GL = GI x available carbohydrate in one serving / 100, else None."""
    carbohydrate = food.get("serving_carb_g")
    if gi is None or carbohydrate is None or not food.get("serving_unit"):
        return None
    if str(food.get("source", "")).startswith("USDA"):
        # USDA carbohydrate includes fibre ("by difference"), so take it out.
        if food.get("serving_fibre_g") is None:
            return None
        carbohydrate = max(0.0, carbohydrate - food["serving_fibre_g"])
    return round(gi * carbohydrate / 100, 1)


def _database() -> sqlite3.Connection:
    """(Re)build the SQLite table whenever the CSV is newer than the database."""
    config.INSTANCE_DIR.mkdir(exist_ok=True)
    stale = (not config.FOOD_DB.exists()
             or config.FOOD_DB.stat().st_mtime < config.FOOD_CSV.stat().st_mtime)
    connection = sqlite3.connect(config.FOOD_DB)
    connection.row_factory = sqlite3.Row
    if stale:
        with open(config.FOOD_CSV, encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            columns = reader.fieldnames
            rows = [[row[c] if row[c] != "" else None for c in columns] for row in reader]
        types = ["REAL" if c.endswith(("_g", "_mg", "_kcal", "_grams")) or c == "south_indian"
                 else "TEXT" for c in columns]
        with connection:
            connection.execute("DROP TABLE IF EXISTS foods")
            connection.execute("CREATE TABLE foods (%s)" % ", ".join(
                f'"{c}" {t}' for c, t in zip(columns, types)))
            connection.executemany(
                "INSERT INTO foods VALUES (%s)" % ",".join("?" * len(columns)), rows)
    return connection


def safe_foods(profile: dict) -> list:
    """Foods that match the diet type and contain nothing the user must avoid."""
    classes = ALLOWED_CLASSES[profile["diet_type"]]
    connection = _database()
    try:
        rows = connection.execute(
            "SELECT * FROM foods WHERE diet_class IN (%s)" % ",".join("?" * len(classes)),
            classes).fetchall()
    finally:
        connection.close()

    allergies = set(profile.get("allergies") or [])
    typed = list(profile.get("other_allergies") or [])
    dislikes = list(profile.get("dislikes") or [])
    foods = []
    for row in map(dict, rows):
        contains = set((row["allergens"] or "").split(";"))
        if allergies & contains:
            continue
        # With any allergy, a food with uncertain ingredients is left out.
        if (allergies or typed) and row["allergen_info"] != "known":
            continue
        text = f"{row['name']} {row['ingredients']}".lower()
        # "peanuts" should also match "peanut"
        if any(word.rstrip("s") in text for word in typed + dislikes):
            continue
        foods.append(row)
    return foods


def _ordered(foods: list, meal: str, kind: str, profile: dict, rng: random.Random) -> list:
    """Candidates for one place on the plate, preferred ones first."""
    items = [f for f in foods
             if kind in f["kinds"].split(",") and meal in f["meals"].split(",")]
    rng.shuffle(items)
    goal = GOAL_SORT.get(profile.get("diet_goal"))
    if goal:
        column, higher = goal
        items.sort(key=lambda f: (f[column] is None, -(f[column] or 0) if higher else (f[column] or 0)))
        items = items[:max(4, len(items) * 2 // 3)]   # keep variety among the better ones
        rng.shuffle(items)
    likes = profile.get("likes") or []
    south = profile.get("south_indian")
    items.sort(key=lambda f: (
        not any(w in f"{f['name']} {f['ingredients']}".lower() for w in likes),
        bool(south) and not f["south_indian"]))
    return items


def _summary(food: dict, gi: dict) -> dict:
    keys = ("name", "source", "serving_unit", "serving_energy_kcal", "serving_protein_g",
            "serving_carb_g", "serving_fat_g", "serving_fibre_g")
    summary = {k: food[k] for k in keys}
    summary["glycaemic_load"] = glycaemic_load(food, gi.get(food["food_code"]))
    return summary


def _gl_note(days: list) -> str:
    shown = any(f["glycaemic_load"] is not None
                for day in days for meal in day["meals"].values() for f in meal)
    if shown:
        return ("Glycaemic load is shown only for foods with a documented GI value "
                "(data/gi_values.csv): GI x available carbohydrate per serving / 100.")
    return ("Glycaemic load: unavailable. The food datasets used do not provide verified GI "
            "values, so it is not estimated.")


def build_plan(profile: dict, analysis: dict = None):
    """Return None until age and diet type are known."""
    if not profile or not profile.get("diet_type") or not profile.get("age") or not data_available():
        return None

    foods = safe_foods(profile)
    # A confident model result (or the user's own answer) can adjust the order
    # of foods. It never overrides allergies, diet type or a goal the user chose.
    acne, acne_source = resolve_condition(analysis, profile, "acne", "acne_level", ACNE_PRESENT)
    acne_adjusted = acne in ACNE_PRESENT and profile.get("diet_goal") in (None, "", "balanced")
    if acne_adjusted:
        profile = {**profile, "diet_goal": "low_sugar"}
    gi = gi_values()
    # The same answers always give the same plan. Only answers that change WHICH foods are suitable seed the
    # order; age used to be in this list, which shuffled the week for no nutritional reason.
    rng = random.Random(repr(sorted((k, repr(v)) for k, v in profile.items()
                                    if k in ("diet_type", "allergies", "other_allergies", "dislikes", "likes",
                                             "diet_goal", "south_indian"))))
    pools = {(meal, kind): _ordered(foods, meal, kind, profile, rng)
             for meal in MEALS
             for kind in ("tiffin", "tiffin_side", "onepot", "staple", "curry", "side", "snack")}
    used = {}
    today = set()    # main dishes already served on the current day

    def pick(meal, kind):
        """Take the next food in the pool, so the week has variety."""
        pool = pools[(meal, kind)]
        if not pool:
            return None
        index = used.get(kind, 0)
        for step in range(len(pool)):
            food = pool[(index + step) % len(pool)]
            # Chutneys and sambar may repeat; main dishes should not.
            if kind == "tiffin_side" or food["food_code"] not in today:
                break
        used[kind] = index + step + 1
        today.add(food["food_code"])
        return food

    days = []
    for number, day in enumerate(DAYS):
        today.clear()
        meals = {
            "breakfast": [pick("breakfast", "tiffin"), pick("breakfast", "tiffin_side")],
            "snack": [pick("snack", "snack")],
        }
        # Lunch alternates between a one-pot dish and rice/roti with curry.
        if number % 2 and pools[("lunch", "onepot")]:
            meals["lunch"] = [pick("lunch", "onepot"), pick("lunch", "side")]
        else:
            meals["lunch"] = [pick("lunch", "staple"), pick("lunch", "curry"), pick("lunch", "side")]
        style = number % 3
        if style == 0 and pools[("dinner", "tiffin")]:
            meals["dinner"] = [pick("dinner", "tiffin"), pick("dinner", "tiffin_side")]
        elif style == 1 and pools[("dinner", "onepot")]:
            meals["dinner"] = [pick("dinner", "onepot"), pick("dinner", "side")]
        else:
            meals["dinner"] = [pick("dinner", "staple"), pick("dinner", "curry")]

        cleaned = {}
        for meal in MEALS:
            seen, items = set(), []
            for food in meals[meal]:
                if food and food["food_code"] not in seen:
                    seen.add(food["food_code"])
                    items.append(_summary(food, gi))
            cleaned[meal] = items
        days.append({"day": day, "meals": cleaned})

    alternatives = {
        meal: [f["name"] for f in (pools[(meal, "tiffin")] or pools[(meal, "snack")])[:6]]
        for meal in ("breakfast", "snack")
    }
    alternatives["lunch"] = [f["name"] for f in pools[("lunch", "onepot")][:6]]
    alternatives["dinner"] = [f["name"] for f in pools[("dinner", "curry")][:6]]

    notes = []
    if acne_adjusted:
        notes.append(f"Acne ({acne.replace('_', ' ')}, {acne_source}): foods with less free sugar "
                     "are listed first. Research on diet and acne is still limited; food choices "
                     "do not treat acne. This rule is pending expert validation.")
    if profile["age"] < 18:
        notes.append("Under 18: please go through any food changes with a parent and a doctor.")
    if profile.get("allergies") or profile.get("other_allergies"):
        notes.append("Foods with uncertain ingredients were excluded. Always check labels and "
                     "ingredients yourself; cross-contamination cannot be detected.")
    if profile.get("other_allergies"):
        notes.append("Allergies you typed are matched against ingredient words only: "
                     + ", ".join(profile["other_allergies"]) + ".")

    return {
        "days": days,
        "today": days[0],
        "available_count": len(foods),
        "alternatives": alternatives,
        "hydration": HYDRATION,
        "balance": BALANCE,
        "notes": notes,
        "gl_note": _gl_note(days),
    }
