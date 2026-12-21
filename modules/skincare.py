"""Rule-based skincare routine."""
from modules.rules import load_rules

SKIN_TYPES = ("oily", "dry", "normal", "combination")
ACNE_GRADES = ("none", "mild", "moderate", "severe", "very_severe")
CONFIRMATION_FIELDS = {"skin_type": "skin_ai", "acne": "acne_ai"}   # profile answer per result


def resolve_condition(analysis: dict, profile: dict, key: str, profile_key: str, allowed: tuple):
    """Pick the value to use: a confident model result, else the user's own answer.

    Returns (value, source) where source says where the value came from.
    """
    result = (analysis or {}).get(key) or {}
    if key == "acne" and (profile or {}).get(profile_key) == "none":
        # The model cannot say "no acne", so the person's own "none" always wins.
        return "none", "self-reported"
    awaiting = False
    answer = (profile or {}).get(CONFIRMATION_FIELDS[key])
    if result.get("needs_confirmation") and answer != "accept":
        # An experimental result is never used for advice until the person accepts it.
        awaiting = bool(result.get("available")) and answer != "reject"
        result = {}
    if result.get("available") and not result.get("uncertain"):
        label = result["label"].lower().replace(" ", "_")
        label = "none" if label.startswith("no") and label != "normal" else label
        if label in allowed:
            return label, "model prediction"
    reported = (profile or {}).get(profile_key)
    if reported in allowed:
        return reported, "self-reported"
    if awaiting:
        return "unknown", "AI suggestion not yet confirmed"
    return "unknown", "not available"


def build_routine(analysis: dict, profile: dict) -> dict:
    rules = load_rules("skincare_rules.json")
    profile = profile or {}
    skin_type, skin_source = resolve_condition(analysis, profile, "skin_type", "skin_type", SKIN_TYPES)
    acne, acne_source = resolve_condition(analysis, profile, "acne", "acne_level", ACNE_GRADES)
    skin = rules["skin_types"][skin_type]
    acne_rule = rules["acne"][acne]
    sensitive = profile.get("sensitivity") == "yes"
    preferences = profile.get("skin_preferences") or []

    morning = [
        ("Cleanse", skin["cleanser"] + ". Massage gently for 20 to 30 seconds and rinse."),
        ("Moisturise", skin["moisturiser"] + "."),
        ("Protect", skin["sunscreen"] + ". Apply about 15 minutes before going out."),
    ]
    evening = [
        ("Remove", "Remove sunscreen and make-up."),
        ("Cleanse", skin["cleanser"] + "."),
        ("Moisturise", skin["moisturiser"] + "."),
    ]

    tips = list(skin["notes"]) + list(acne_rule["care"])
    tips += [rules["preferences"][p] for p in preferences if p in rules["preferences"]]

    return {
        "skin_type": skin_type,
        "skin_source": skin_source,
        "acne": acne,
        "acne_source": acne_source,
        "morning": morning,
        "evening": evening,
        "tips": tips,
        "sensitive_tips": rules["sensitive"] if sensitive else [],
        "hygiene": rules["hygiene"],
        "precautions": rules["precautions"],
        "dermatologist": acne_rule["dermatologist"],
        "see_doctor": rules["see_doctor"],
        "validation_status": rules["validation_status"],
    }
