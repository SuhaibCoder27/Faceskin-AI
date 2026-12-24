"""Builds data/food_data.csv from the two official food datasets.

    python scripts/build_food_data.py

1. Indian Nutrient Databank (INDB): nutrients and recipe ingredients.
2. USDA FoodData Central, SR Legacy: a few fruits, nuts and seeds.

No nutrient value is typed by hand. Glycaemic index / load is left empty
because neither dataset provides it.
"""
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from modules.food_tags import tag_ingredients  # noqa: E402

RAW = config.DATASETS_DIR / "food"
INDB_URL = "https://raw.githubusercontent.com/lindsayjaacks/Indian-Nutrient-Databank-INDB-/main/"
USDA_URL = "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip"

# column in our CSV -> (INDB column, USDA nutrient id)
MAX_SERVING_KCAL = 800
# INDB names with a comma break comma-separated lists in the page translation, so these two get a comma-free display name.
NAME_FIXES = {"BFP276": "Cauliflower pea and potato bhujia (Phoolgobhi, matar aur aloo bhujia)",
              "ASC253": "Paneer apple and pineapple salad"}
NUTRIENTS = {
    "energy_kcal": ("energy_kcal", 1008),
    "protein_g": ("protein_g", 1003),
    "carb_g": ("carb_g", 1005),
    "fat_g": ("fat_g", 1004),
    "fibre_g": ("fibre_g", 1079),
    "freesugar_g": ("freesugar_g", None),   # USDA has no "free sugar" value
    "calcium_mg": ("calcium_mg", 1087),
    "iron_mg": ("iron_mg", 1089),
    "vitc_mg": ("vitc_mg", 1162),
}


def fetch(url: str, name: str) -> Path:
    path = RAW / name
    if not path.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        print("downloading", name)
        request = urllib.request.Request(url, headers={"User-Agent": "faceskin-setup"})
        with urllib.request.urlopen(request, timeout=300) as response:
            path.write_bytes(response.read())
    return path


def round_or_none(value):
    return None if pd.isna(value) else round(float(value), 2)


def indb_rows(selection: list) -> list:
    foods = pd.read_excel(fetch(INDB_URL + "INDB.xlsx", "INDB.xlsx")).set_index("food_code")
    recipes = pd.read_excel(fetch(INDB_URL + "recipes.xlsx", "recipes.xlsx"))
    rows = []
    rules = json.loads((config.DATA_DIR / "food_meta_rules.json").read_text(encoding="utf-8"))
    for code, kinds, meals, south, *rest in selection:
        if code not in foods.index:
            print("  skipped, not in INDB:", code)
            continue
        food = foods.loc[code]
        parts = recipes[recipes.recipe_code == code]
        # Check both the recipe's own wording and the matched database name,
        # plus the dish name itself, so an allergen is less likely to be missed.
        names = [str(n) for column in ("ingredient_name_org", "food_name")
                 for n in parts[column].dropna()]
        tags = tag_ingredients(names + [str(food.food_name)] if names else [])
        row = {
            "food_code": code, "name": NAME_FIXES.get(code, str(food.food_name)).strip(), "source": "INDB",
            "kinds": kinds, "meals": meals, "south_indian": south,
            "entry_type": "dish",
            "region": rest[0] if rest else None,   # filled from the rules below for older rows
            "serving_unit": food.servings_unit if isinstance(food.servings_unit, str) else "serving",
            "serving_grams": None,
            "ingredients": "; ".join(sorted({str(n).strip().lower()
                                             for n in parts.ingredient_name_org.dropna()})),
        }
        for ours, (theirs, _) in NUTRIENTS.items():
            row[ours] = round_or_none(food[theirs])
            row["serving_" + ours] = round_or_none(food["unit_serving_" + theirs])
        # Some recipes have no serving size: show the per-100 g values instead.
        if row["serving_energy_kcal"] is None:
            row["serving_unit"], row["serving_grams"] = "100 g", 100
            for ours in NUTRIENTS:
                row["serving_" + ours] = row[ours]
        row.update(tags)
        if row["region"] is None:
            text = str(food.food_name).lower()
            row["region"] = ("south" if south else
                             "north" if any(w in text for w in rules["north_words"]) else "pan")
        rows.append(row)
    return rows


def usda_rows(selection: list) -> list:
    archive = zipfile.ZipFile(io.BytesIO(fetch(USDA_URL, "usda_sr_legacy.zip").read_bytes()))

    def table(name: str) -> pd.DataFrame:
        member = next(m for m in archive.namelist() if m.split("/")[-1] == name)
        with archive.open(member) as handle:
            return pd.read_csv(handle, low_memory=False)

    foods, values = table("food.csv"), table("food_nutrient.csv")
    rows = []
    for description, name, kinds, meals, south, grams in selection:
        match = foods[foods.description == description]
        if match.empty:
            print("  skipped, not in USDA:", description)
            continue
        fdc_id = int(match.fdc_id.iloc[0])
        amounts = values[values.fdc_id == fdc_id].set_index("nutrient_id").amount
        unit = f"{grams:g} g"
        tags = tag_ingredients([name])
        row = {"food_code": f"USDA{fdc_id}", "name": name, "source": "USDA SR Legacy",
               "entry_type": "ingredient", "region": "south" if south else "pan",
               "kinds": kinds, "meals": meals, "south_indian": south,
               "serving_unit": unit, "serving_grams": grams, "ingredients": name.lower()}
        for ours, (_, nutrient_id) in NUTRIENTS.items():
            value = amounts.get(nutrient_id) if nutrient_id else None
            row[ours] = None if value is None else round_or_none(value)
            row["serving_" + ours] = None if value is None else round_or_none(value * grams / 100)
        row.update(tags)
        rows.append(row)
    return rows


def label(frame: pd.DataFrame) -> pd.DataFrame:
    """Add the relative cost tier and cooking effort from data/food_meta_rules.json."""
    rules = json.loads((config.DATA_DIR / "food_meta_rules.json").read_text(encoding="utf-8"))

    def has(text, words):
        return any(w in text for w in words)

    tiers, efforts = [], []
    for _, r in frame.iterrows():
        text = f"{r['name']} {r['ingredients']}".lower()
        tiers.append("premium" if has(text, rules["cost_premium_words"])
                     else "moderate" if has(text, rules["cost_moderate_words"]) else "affordable")
        name = str(r["name"]).lower()
        if r["entry_type"] == "ingredient" or has(name, rules["effort_none_words"]):
            efforts.append("none")
        elif has(name, rules["effort_long_words"]):
            efforts.append("long")
        elif has(name, rules["effort_quick_words"]):
            efforts.append("quick")
        else:
            efforts.append("standard")
    frame["cost_tier"], frame["effort"] = tiers, efforts
    return frame


def main():
    dishes = json.loads((config.DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    frame = pd.DataFrame(indb_rows(dishes["indb"]) + usda_rows(dishes["usda"]))
    # INDB's "serving" is sometimes the whole recipe (e.g. 4,800 kcal for one "plate").
    # A single serving above this is not credible, so the entry is left out, not corrected.
    implausible = frame[frame["serving_energy_kcal"] > MAX_SERVING_KCAL]
    for _, r in implausible.iterrows():
        print(f"  left out, serving size not credible: {r['food_code']} {r['name']} "
              f"({r['serving_energy_kcal']:.0f} kcal per {r['serving_unit']})")
    frame = label(frame[~frame.index.isin(implausible.index)].copy())
    frame["allergens"] = frame["allergens"].apply(";".join)
    frame["glycaemic_index"] = None     # fill only from a cited, verified source
    frame["glycaemic_load"] = None
    frame.to_csv(config.FOOD_CSV, index=False, encoding="utf-8")
    print(f"wrote {len(frame)} foods to {config.FOOD_CSV.name}")


if __name__ == "__main__":
    main()
