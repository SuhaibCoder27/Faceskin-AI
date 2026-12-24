"""Explains a plan: which of the person's inputs shaped it, and why each part looks the way it does.

It only READS the finished plan and the profile, so an explanation can never disagree with the plan it explains.
Nothing here chooses or scores anything. Reasons are fixed English sentences (translated like the rest of the
pages); a reason is listed only when the rule it describes actually fired.
"""

from modules import diet, questionnaire
from modules.rules import load_rules

AREAS = ("Skincare", "Face packs", "Diet", "Exercise", "Daily timetable")
_EXPANDED = {"onion", "garlic", "milk", "curd", "paneer", "ghee", "butter", "cheese"}   # words a food restriction adds


def _list(values) -> str:
    return ", ".join(str(v) for v in values)


def inputs_used(profile: dict, routine: dict, packs: dict, diet_view, ex_plan) -> list:
    """[(input label, value, [areas it changed])] for answers that really affect this plan."""
    rows = []

    def add(label, value, areas):
        rows.append({"label": label, "value": value, "areas": list(areas)})

    skin = routine["skin_type"]
    if skin != "unknown":
        add("Skin type", skin.capitalize() + " (" + routine["skin_source"] + ")", ["Skincare", "Face packs"])
    if routine["acne"] not in ("unknown", "none"):
        add("Acne level", routine["acne"].replace("_", " ").capitalize() + " (" + routine["acne_source"] + ")",
            ["Skincare", "Face packs", "Diet"])
    if routine["sensitive"]:
        add("Sensitive skin", "Yes", ["Skincare", "Face packs"])
    if profile.get("concerns"):
        add("Skin concerns", _list(questionnaire.CONCERNS.get(c, c) for c in profile["concerns"]), ["Skincare"])
    if profile.get("existing_products"):
        add("Products you already use", _list(questionnaire.EXISTING_PRODUCTS.get(p, p) for p in profile["existing_products"]),
            ["Skincare", "Face packs"])
    if profile.get("skin_irritated"):
        add("Skin currently irritated", "Yes", ["Face packs"])
    if profile.get("allergies") or profile.get("other_allergies"):
        labels = diet.allergen_labels()
        listed = [labels.get(a, a) for a in profile.get("allergies") or []]
        if profile.get("other_allergies"):
            listed.append("Foods you typed")                      # their own words are not echoed back untranslated
        add("Allergies", _list(listed), ["Skincare", "Face packs", "Diet"])
    if profile.get("budget") == "low":
        add("Budget", "Keep it minimal", ["Skincare"])
    if diet_view:
        add("Diet type", diet.DIET_TYPES.get(profile["diet_type"], profile["diet_type"]), ["Diet"])
        if profile.get("dislikes"):
            listed = [questionnaire.RESTRICTIONS[r] for r in ("no_onion_garlic", "avoid_dairy") if r in (profile.get("restrictions") or [])]
            if [w for w in profile["dislikes"] if w not in _EXPANDED]:
                listed.append("Foods you typed")
            add("Foods you dislike", _list(listed), ["Diet"])
        region = profile.get("region") or ("south" if profile.get("south_indian") else "any")
        if region != "any":
            add("Regional food preference", diet.REGIONS[region], ["Diet"])
        if profile.get("likes"):
            add("Favourite foods", "Foods you typed", ["Diet"])
        if profile.get("ingredients_have"):
            add("Ingredients at home", "Foods you typed", ["Diet"])
        if profile.get("cook_time") in diet.COOK_TIMES and profile["cook_time"] != "any":
            add("Cooking time", diet.COOK_TIMES[profile["cook_time"]], ["Diet"])
        if profile.get("food_budget") in ("affordable", "moderate"):
            add("Food budget", diet.FOOD_BUDGETS[profile["food_budget"]], ["Diet"])
        if profile.get("meal_style") in diet.MEAL_STYLES and profile["meal_style"] != "none":
            add("Meal preference", diet.MEAL_STYLES[profile["meal_style"]], ["Diet"])
    if ex_plan:
        add("Fitness level", ex_plan["level"].capitalize(), ["Exercise"])
        add("Fitness goal", ex_plan["goal"], ["Exercise"])
        add("Minutes per session", str(ex_plan["minutes"]), ["Exercise", "Daily timetable"])
        if profile.get("preferred_activities"):
            add("Activities you enjoy", _list(questionnaire.PREFERRED_ACTIVITIES.get(a, a)
                                              for a in profile["preferred_activities"]), ["Exercise"])
        if (profile.get("exercise_setting") or "either") != "either":
            add("Where you exercise", questionnaire.EXERCISE_SETTINGS[profile["exercise_setting"]], ["Exercise"])
        if profile.get("limitations"):
            known = load_rules("exercise_rules.json")["limitations"]
            add("Limitations", _list(known[k]["label"] for k in profile["limitations"] if k in known), ["Exercise"])
    if profile.get("age"):
        add("Age group", profile.get("age_range") or str(profile["age"]), ["Exercise", "Diet", "Daily timetable"])
    add("Your daily times", "Wake, meals and bedtime", ["Daily timetable"])
    return rows


def reasons(profile: dict, routine: dict, packs: dict, diet_view, ex_plan) -> dict:
    """{area: [sentence, ...]} for decisions that actually happened in this plan."""
    out = {a: [] for a in AREAS}
    skin = routine["skin_type"]
    if skin != "unknown":
        out["Skincare"].append(f"Cleanser, moisturiser and sunscreen are chosen for {skin} skin.")
    else:
        out["Skincare"].append("Your skin type is not known yet, so the routine is kept general. Answer the skin questions to improve it.")
    if routine["acne"] not in ("unknown", "none"):
        out["Skincare"].append("No acne treatment is prescribed. Please ask a pharmacist or dermatologist before using any acne product.")
    if routine["sensitive"]:
        out["Skincare"].append("Because your skin is sensitive, fragrance-free products and a patch test come first.")
    optional = [p for p in routine["products"] if p["kind"] == "optional"]
    if optional:
        out["Skincare"].append("One optional serum is suggested for your main concern. You can skip it.")
    elif profile.get("concerns") or routine["acne"] not in ("unknown", "none"):
        out["Skincare"].append("No extra serum was added: fewer products means less risk of irritation.")
    if routine["prescription"]:
        out["Skincare"].append("You use a doctor-prescribed treatment, so nothing new was added.")
    if routine["budget_low"]:
        out["Skincare"].append("Your budget is low, so the routine stays at the basic steps.")
    if profile.get("allergies") or profile.get("other_allergies"):
        out["Skincare"].append("Ingredients from your allergy answers are listed to avoid on every label.")

    if packs.get("recommended"):
        out["Face packs"].append("The face pack is optional, suited to your skin type and checked against your allergies.")
    else:
        out["Face packs"].extend(packs.get("stops") or [])

    if diet_view:
        out["Diet"].append("Every food matches your diet type and contains nothing from your allergy answers.")
        if profile.get("diet_goal") == "low_sugar":
            out["Diet"].append("Foods lower in free sugar are listed first.")
        region = profile.get("region") or ("south" if profile.get("south_indian") else "any")
        if region == "south":
            out["Diet"].append("South Indian dishes are listed first because you prefer them.")
        elif region == "north":
            out["Diet"].append("North Indian dishes are listed first because you prefer them.")
        if profile.get("likes"):
            out["Diet"].append("Foods you like are listed first when they are safe for you.")
        if profile.get("ingredients_have"):
            out["Diet"].append("Dishes that use ingredients you have at home are listed first.")
        if profile.get("cook_time") in ("quick", "moderate"):
            out["Diet"].append("Dishes that take less effort to cook are listed first.")
        if profile.get("food_budget") in ("affordable", "moderate"):
            out["Diet"].append("Foods in a higher relative cost group are left out while enough other foods remain.")
        if profile.get("meal_style") == "light_dinner":
            out["Diet"].append("Dinner dishes with fewer calories per serving are listed first.")
        elif profile.get("meal_style") == "protein_focus":
            out["Diet"].append("Dishes with more protein per serving are listed first.")
        elif profile.get("meal_style") == "one_pot":
            out["Diet"].append("One-pot meals are used for lunch and dinner where possible.")
        if profile.get("dislikes"):
            out["Diet"].append("Foods you dislike are left out.")
        out["Diet"].append("Meals change through the week so you do not eat the same main dish every day.")

    if ex_plan:
        level = ex_plan["level"]
        out["Exercise"].append({
            "gentle": "You are starting out, so the plan is gentle and has two rest days.",
            "moderate": "Your plan uses light and moderate activities. Jogging is kept for people who are active most days.",
            "advanced": "Because you are active most days, the plan includes jogging.",
        }[level])
        if ex_plan["needs_clearance"]:
            out["Exercise"].append("Because of a health limitation, sessions are kept short and gentle until a doctor agrees.")
        elif profile.get("limitations"):
            out["Exercise"].append("Activities that do not suit your limitation were replaced.")
        if profile.get("preferred_activities"):
            out["Exercise"].append("Gentle days use activities you enjoy. Strength and jogging days keep their place so the weekly targets are still met.")
        if ex_plan["setting"] == "home":
            out["Exercise"].append("You prefer to exercise at home, so walking is done indoors and jogging is not used.")
        out["Exercise"].append("Each session length matches the time you have, with a gentle cap while you are starting out.")
    out["Daily timetable"].append("Exercise is placed away from meals, and skincare follows your wake-up and bedtime.")
    return {k: v for k, v in out.items() if v}


def not_used(profile: dict) -> list:
    """Honest list of things the plan does NOT use, so nobody thinks the photo decides everything."""
    items = ["Your photo is only used for skin type and acne when you accept the result; it never decides diet or exercise."]
    items.append("Food budget uses relative cost groups, not prices, because the food data has no prices.")
    return items


def build(profile: dict, routine: dict, packs: dict, diet_view, ex_plan) -> dict:
    profile = profile or {}
    return {"inputs": inputs_used(profile, routine, packs, diet_view, ex_plan),
            "reasons": reasons(profile, routine, packs, diet_view, ex_plan),
            "not_used": not_used(profile)}
