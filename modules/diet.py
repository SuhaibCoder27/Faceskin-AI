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
# Meal-preference answers (all optional). They only re-order foods that are ALREADY safe.
REGIONS = {"any": "No preference", "south": "South Indian", "north": "North Indian"}
COOK_TIMES = {"any": "No limit", "quick": "Quick (about 15 minutes or no cooking)",
              "moderate": "Up to a normal home-cooked meal"}
FOOD_BUDGETS = {"affordable": "Affordable everyday foods", "moderate": "Moderate",
                "premium": "Premium foods are fine"}
MEAL_STYLES = {"none": "No special preference", "light_dinner": "A lighter dinner",
               "protein_focus": "More protein in each meal", "one_pot": "One-pot meals where possible"}
# How many cooking-effort levels each cooking-time choice allows (labels: data/food_meta_rules.json).
_EFFORT_RANK = {"none": 0, "quick": 1, "standard": 2, "long": 3}
_MAX_EFFORT = {"quick": 1, "moderate": 2}
_TIER_RANK = {"affordable": 0, "moderate": 1, "premium": 2}
MIN_OPTIONS = 3        # fewer safe foods than this for a meal is reported to the user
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


def _text(food: dict) -> str:
    return f"{food['name']} {food['ingredients']}".lower()


def _matches(food: dict, words: list) -> int:
    text = _text(food)
    return sum(1 for w in words if w and w.rstrip("s") in text)


def _preference_score(food: dict, meal: str, profile: dict) -> int:
    """Higher = better fit for the person's preferences. Never used to admit an unsafe food."""
    score = 3 * _matches(food, profile.get("likes") or [])
    score += 2 * min(_matches(food, profile.get("ingredients_have") or []), 3)
    region = profile.get("region") or ("south" if profile.get("south_indian") else "any")
    if region != "any":
        score += 2 if food.get("region") == region else (-1 if food.get("region") in ("south", "north") else 0)
    limit = _MAX_EFFORT.get(profile.get("cook_time"))
    if limit is not None:
        over = _EFFORT_RANK.get(food.get("effort"), 2) - limit
        score -= 2 * max(0, over)
    if profile.get("meal_style") == "one_pot" and "onepot" in food["kinds"].split(","):
        score += 2
    return score


def _ordered(foods: list, meal: str, kind: str, profile: dict, rng: random.Random) -> list:
    """Candidates for one place on the plate, preferred ones first."""
    items = [f for f in foods
             if kind in f["kinds"].split(",") and meal in f["meals"].split(",")]
    budget = profile.get("food_budget") or "premium"
    if budget in ("affordable", "moderate"):
        # Keep premium-tier foods out of the rotation as long as enough other foods remain.
        limit = 0 if budget == "affordable" else 1
        within = [f for f in items if _TIER_RANK.get(f.get("cost_tier"), 0) <= limit]
        if len(within) >= 4 or (within and len(within) == len(items)):
            items = within
    rng.shuffle(items)
    goal = GOAL_SORT.get(profile.get("diet_goal"))
    if goal:
        column, higher = goal
        items.sort(key=lambda f: (f[column] is None, -(f[column] or 0) if higher else (f[column] or 0)))
        items = items[:max(4, len(items) * 2 // 3)]   # keep variety among the better ones
        rng.shuffle(items)
    style = profile.get("meal_style")
    if style == "protein_focus":
        items.sort(key=lambda f: -(f["serving_protein_g"] or 0))
        items = items[:max(4, len(items) * 2 // 3)]
        rng.shuffle(items)
    elif style == "light_dinner" and meal == "dinner":
        items.sort(key=lambda f: (f["serving_energy_kcal"] is None, f["serving_energy_kcal"] or 0))
        items = items[:max(4, len(items) * 2 // 3)]
        rng.shuffle(items)
    items.sort(key=lambda f: -_preference_score(f, meal, profile))   # stable: ties keep the shuffled order
    return items


def _summary(food: dict, gi: dict) -> dict:
    keys = ("name", "source", "cost_tier", "serving_unit", "serving_energy_kcal", "serving_protein_g",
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


def _limited(pools: dict) -> list:
    """Plain-language warnings when too few safe foods remain for a meal (never filled with unsafe ones)."""
    warnings = []
    for meal in MEALS:
        main = {f["food_code"] for kind in ("tiffin", "onepot", "curry", "staple", "snack")
                for f in pools[(meal, kind)]}
        if not main:
            warnings.append({"meal": meal, "count": 0})
        elif len(main) < MIN_OPTIONS:
            warnings.append({"meal": meal, "count": len(main)})
    return warnings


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
                                             "diet_goal", "south_indian", "region", "ingredients_have", "cook_time",
                                             "food_budget", "meal_style"))))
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
        every = 1 if profile.get("meal_style") == "one_pot" else 2
        if (number % every == (every - 1)) and pools[("lunch", "onepot")]:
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

    # Alternatives: other foods that are safe for this person and fit their preferences,
    # leaving out whatever is already in the week.
    planned = {item["name"] for day in days for items in day["meals"].values() for item in items}
    alternatives = {}
    for meal in MEALS:
        kinds = {"breakfast": ("tiffin",), "snack": ("snack",),
                 "lunch": ("onepot", "curry", "staple"), "dinner": ("onepot", "curry", "tiffin")}[meal]
        names = []
        for kind in kinds:
            for f in pools[(meal, kind)]:
                if f["name"] not in planned and f["name"] not in names:
                    names.append(f["name"])
        alternatives[meal] = names[:6]
    warnings = _limited(pools)

    notes = []
    if acne_adjusted:
        notes.append(f"Acne ({acne.replace('_', ' ')}, {acne_source}): foods with less free sugar "
                     "are listed first. Research on diet and acne is still limited; food choices "
                     "do not treat acne. This rule is pending expert validation.")
    budget = profile.get("food_budget")
    if budget in ("affordable", "moderate"):
        over = {f["name"] for day in days for items in day["meals"].values() for f in items
                if _TIER_RANK.get(f.get("cost_tier"), 0) > (0 if budget == "affordable" else 1)}
        if over:
            notes.append("A few dishes from a higher relative cost group were used because too few other safe "
                         "dishes were available for some meals.")
        notes.append("Food budget: foods are grouped into relative cost tiers (affordable, moderate, "
                     "premium) from their ingredients. These are not prices; they only decide which foods "
                     "are offered first.")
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
        "warnings": warnings,
        "alternatives": alternatives,
        "hydration": HYDRATION,
        "balance": BALANCE,
        "notes": notes,
        "gl_note": _gl_note(days),
    }
