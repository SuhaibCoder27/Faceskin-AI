"""Derives allergen and diet tags from ingredient names."""
import re

from modules.rules import load_rules


def _has(text: str, words: list, exceptions: list = ()) -> bool:
    for phrase in exceptions:
        text = text.replace(phrase, " ")
    return any(re.search(rf"\b{re.escape(word)}\b", text) for word in words)


def tag_ingredients(ingredients: list) -> dict:
    """ingredients: list of names. Returns allergens, diet class and certainty."""
    rules = load_rules("food_rules.json")
    text = " | ".join(str(i).lower() for i in ingredients)

    allergens = [key for key, rule in rules["allergens"].items()
                 if _has(text, rule["words"], rule["exceptions"])]

    if _has(text, rules["meat_words"]) or _has(text, rules["fish_words"]):
        diet_class = "nonveg"
    elif "egg" in allergens:
        diet_class = "egg"
    elif "dairy" in allergens or _has(text, ["honey"]):
        diet_class = "vegetarian"
    else:
        diet_class = "vegan"

    unknown = not ingredients or _has(text, rules["unknown_ingredients"])
    return {"allergens": allergens, "diet_class": diet_class,
            "allergen_info": "unknown" if unknown else "known"}
