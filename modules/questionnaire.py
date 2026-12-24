"""The one short questionnaire. It only turns answers into the profile the other modules read."""
import re

from modules import diet, skincare
from modules.rules import load_rules
from modules.validation import FormError, choice, choices, words

AGE_RANGES = {"13-17": 15, "18-25": 22, "26-35": 30, "36-45": 40, "46-60": 53, "60+": 65}
SENSITIVITY = {"yes": "Yes, it stings or reddens easily", "no": "No", "unsure": "Not sure"}
EXISTING_PRODUCTS = {
    "cleanser": "Face wash or cleanser", "moisturiser": "Moisturiser", "sunscreen": "Sunscreen",
    "active": "Serum or acid (vitamin C, glycolic, salicylic, retinol)",
    "prescription": "A treatment prescribed by a doctor",
}
CONCERNS = {
    "acne": "Acne or spots", "oiliness": "Oily or shiny skin", "dryness": "Dry or tight skin",
    "redness": "Redness", "dark_spots": "Dark spots or marks", "uneven_tone": "Uneven skin tone",
    "dark_circles": "Dark circles", "pores": "Large pores", "fine_lines": "Fine lines",
}
RESTRICTIONS = {
    "no_onion_garlic": "No onion or garlic", "avoid_dairy": "Avoid milk products",
    "low_sugar": "Prefer less sugar", "south_indian": "Prefer South Indian food",
}
SKIN_FEEL = {
    "tight": "Tight, dry or flaky", "comfortable": "Comfortable, neither dry nor shiny",
    "shiny_all": "Shiny all over", "shiny_tzone": "Shiny on forehead and nose, normal or dry elsewhere",
    "unsure": "Not sure",
}
FITNESS = {
    "beginner": ("Beginner: mostly sitting", "low", "beginner"),
    "some": ("Some activity: active some days", "moderate", "intermediate"),
    "regular": ("Regular: active most days", "high", "advanced"),
}
BUDGETS = {"low": "Keep it minimal and low cost", "medium": "Moderate", "flexible": "Flexible"}
EXERCISE_TIMES = {"morning": "Morning", "evening": "Evening"}
EXERCISE_SETTINGS = {"either": "No preference", "home": "At home", "outdoor": "Outdoors"}
PREFERRED_ACTIVITIES = {"walking": "Walking", "yoga": "Yoga", "stretching": "Stretching",
                        "breathing": "Breathing exercises", "bodyweight": "Bodyweight exercises",
                        "jogging": "Jogging (only offered when it is suitable)"}
MINUTES = (15, 20, 30, 45, 60)
SCHEDULE_FIELDS = (("wake", "Wake up", "06:30"), ("breakfast", "Breakfast", "08:00"),
                   ("lunch", "Lunch", "13:00"), ("snack", "Evening snack", "17:00"),
                   ("dinner", "Dinner", "20:00"), ("sleep", "Bedtime", "22:30"))
_TIME = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def skin_type_from_answers(feel, tight_after_wash):
    """oily / dry / normal / combination from two questions, or None when unclear."""
    result = {"tight": "dry", "comfortable": "normal", "shiny_all": "oily",
              "shiny_tzone": "combination"}.get(feel)
    if result is None and tight_after_wash == "yes":
        return "dry"
    return result


def parse(form) -> dict:
    """Validate the form. Raises FormError with a plain message."""
    age_range = choice(form, "age_range", "Age range", AGE_RANGES)
    diet_type = choice(form, "diet_type", "Diet preference", diet.DIET_TYPES)
    fitness = choice(form, "fitness", "Fitness level", FITNESS)
    minutes = choice(form, "minutes", "Exercise time", [str(m) for m in MINUTES], required=False)
    restrictions = choices(form, "restrictions", RESTRICTIONS)
    dislikes = words(form, "dislikes")
    dislikes_typed = list(dislikes)
    likes = words(form, "likes")
    # A food named as both liked and disliked is treated as disliked: leaving it out is the safe choice.
    likes = [w for w in likes if w not in dislikes]
    if "no_onion_garlic" in restrictions:
        dislikes += [w for w in ("onion", "garlic") if w not in dislikes]
    if "avoid_dairy" in restrictions:
        dislikes += [w for w in ("milk", "curd", "paneer", "ghee", "butter", "cheese") if w not in dislikes]

    schedule = {}
    for key, label, default in SCHEDULE_FIELDS:
        value = (form.get(key) or default).strip()
        if not _TIME.match(value):
            raise FormError(f"{label} must be a time such as {default}.")
        schedule[key] = value

    feel = choice(form, "skin_feel", "Skin feel", SKIN_FEEL, required=False)
    tight = choice(form, "tight_after_wash", "Skin after washing", ("yes", "no"), required=False)
    skin_type = skin_type_from_answers(feel, tight)
    _, activity, experience = FITNESS[fitness]
    profile = {
        "age_range": age_range, "age": AGE_RANGES[age_range],
        "sensitivity": "yes" if form.get("sensitivity") == "yes" else "no",
        "allergies": choices(form, "allergies", diet.allergen_labels()),
        "other_allergies": words(form, "other_allergies"),
        "existing_products": choices(form, "existing_products", EXISTING_PRODUCTS),
        "concerns": choices(form, "concerns", CONCERNS),
        "skin_type": skin_type, "skin_feel": feel, "tight_after_wash": tight,
        "skin_irritated": form.get("skin_irritated") == "yes",
        "diet_type": diet_type, "dislikes": dislikes, "dislikes_typed": dislikes_typed, "likes": likes,
        "ingredients_have": words(form, "ingredients_have"),
        "region": (choice(form, "region", "Regional food preference", diet.REGIONS, required=False)
                   or ("south" if "south_indian" in restrictions else "any")),
        "cook_time": choice(form, "cook_time", "Cooking time", diet.COOK_TIMES, required=False) or "any",
        "food_budget": choice(form, "food_budget", "Food budget", diet.FOOD_BUDGETS, required=False) or "premium",
        "meal_style": choice(form, "meal_style", "Meal preference", diet.MEAL_STYLES, required=False) or "none",
        "restrictions": restrictions,
        "south_indian": (choice(form, "region", "Regional food preference", diet.REGIONS, required=False)
                         or ("south" if "south_indian" in restrictions else "any")) == "south",
        "avoid_dairy": "avoid_dairy" in restrictions,
        "diet_goal": "low_sugar" if "low_sugar" in restrictions else "balanced",
        "activity_level": FITNESS[fitness][1], "experience": experience,
        "fitness_goal": choice(form, "fitness_goal", "Fitness goal", load_rules("exercise_rules.json")["goals"],
                               required=False) or "general", "minutes": int(minutes or 30),
        "limitations": choices(form, "limitations", load_rules("exercise_rules.json")["limitations"]),
        "preferred_activities": choices(form, "preferred_activities", PREFERRED_ACTIVITIES),
        "exercise_setting": choice(form, "exercise_setting", "Exercise setting", EXERCISE_SETTINGS,
                                   required=False) or "either",
        "exercise_time": choice(form, "exercise_time", "Exercise time of day", EXERCISE_TIMES,
                                required=False) or "morning",
        "budget": choice(form, "budget", "Budget", BUDGETS, required=False) or "medium",
        "schedule": schedule,
        "questionnaire_done": True,
    }
    if skin_type is None:
        profile.pop("skin_type")      # keep any earlier answer
    return profile


def parse_schedule(form) -> dict:
    """Only the six times (used by the 'change my timings' form)."""
    schedule = {}
    for key, label, default in SCHEDULE_FIELDS:
        value = (form.get(key) or default).strip()
        if not _TIME.match(value):
            raise FormError(f"{label} must be a time such as {default}.")
        schedule[key] = value
    return {"schedule": schedule}


assert set(skincare.SKIN_TYPES) >= {"oily", "dry", "normal", "combination"}
