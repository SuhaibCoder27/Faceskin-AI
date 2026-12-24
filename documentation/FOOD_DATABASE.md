# Food database (287 entries)

`data/food_data.csv` is **built, not typed**: `python scripts/build_food_data.py` reads two published datasets and a
selection list (`data/dishes.json`). No nutrient value, allergen or price is entered by hand.

| | Entries | Source |
|---|---|---|
| Prepared dishes (`entry_type = dish`) | 232 | Indian Nutrient Databank (INDB), recipe-level values and recipe ingredient lists |
| Single foods (`entry_type = ingredient`) | 55 | USDA FoodData Central, SR Legacy (2018-04): fruits, vegetables, pulses, grains, millets, nuts, curd, egg, tofu, chicken |
| **Total** | **287** | up from 84 before this change |

The brief asked for "toward at least 250" entries "provided reliable information is available". 287 is above that.
Every row has a `source` and a food code from that source, and all nutrient values are the published ones.

## What was selected and what was left out
* 172 more INDB recipes were chosen (breakfast tiffins, dals, vegetable dishes, pulaos, raitas, chutneys, soups, a few egg,
  fish and chicken dishes) and 45 more USDA single foods (millet, sorghum, amaranth, buckwheat, barley, rice, quinoa, lentils,
  chickpeas, pigeon peas, cowpeas, mung beans, common vegetables and fruits).
* Left out on purpose: desserts, sweets, drinks, deep-fried snacks, baby foods and international dishes.
* **14 entries were dropped because INDB's "serving" is clearly the whole recipe** (for example 4,876 kcal for one plate of paneer
  pulao). The build prints them and leaves them out instead of guessing a serving: any single serving above 800 kcal is excluded
  (`MAX_SERVING_KCAL` in `scripts/build_food_data.py`). Chicken pulao (723 kcal) stays.
* Single foods are never served as a meal on their own. They can be a snack (fruit, nuts, curd) or match "ingredients I have at home".

## Columns added in this change
| Column | Meaning | Where it comes from |
|---|---|---|
| `entry_type` | `dish` (prepared recipe) or `ingredient` (single food) | the source dataset |
| `region` | `south`, `north` or `pan` (no single region claimed) | the selection list; for older rows a keyword rule in `data/food_meta_rules.json` |
| `cost_tier` | **relative** affordability: `affordable`, `moderate`, `premium` | keyword rule on the ingredient names (`data/food_meta_rules.json`). **Not a price.** |
| `effort` | rough cooking effort: `none`, `quick`, `standard`, `long` | keyword rule on the dish name (same file) |

`region`, `cost_tier` and `effort` are **editorial labels, not measured data**. They exist so the plan can honour "South or North
Indian", "affordable" and "quick to cook", and the rules that produce them are in one readable JSON file.

## Counts (from the built file)
* Diet class: vegan 171, vegetarian 81, egg 11, non-vegetarian 24.
* Region: south 82, north 66, pan 139.
* Cost tier: affordable 197, moderate 65, premium 25. Effort: none 70, quick 67, standard 95, long 55.
* Meals: breakfast 61, lunch 151, dinner 187, snack 73 (an entry can serve more than one meal).
* Allergen information: 271 entries have a rule-derived allergen list; 16 are marked `unknown` and are **left out for anyone with an allergy**.

## Honest limits
* **Tamil Nadu coverage is limited by the source.** INDB is mostly North-Indian and institutional recipes. It has idli, dosa, uttapam,
  appam, puttu, upma, sambar, rasam, curd rice, lemon rice and tamarind rice, but not pongal, kootu, keerai masiyal, kambu or ragi
  dishes. They were **not invented**. ICMR-NIN's *Indian Food Composition Tables* (IFCT 2017) is the right source for raw
  millets and regional greens, but it is a licensed book, so importing it needs your approval and was not done.
* "Likes ragi" or "likes kambu" therefore changes little: the list has no such dish to put first.
* **Seasonality is not modelled.** Fruits and vegetables are included, but no month-by-month availability was loaded from a verified source.
* **No prices.** `cost_tier` is a relative group derived from ingredient words (nuts, mushrooms, mutton, prawns, quinoa, medjool dates
  are `premium`; paneer, chicken, fish, egg, broccoli, tofu are `moderate`). It can be wrong for a given market or city.
* Allergen and diet-class tags come from the recipe's ingredient words (`data/food_rules.json`), not from laboratory tests, and cannot see
  cross-contamination or a changed recipe.
* Glycaemic index is still empty (no verified source loaded), so glycaemic load shows "n/a".
* The foods were not reviewed by a dietitian.
