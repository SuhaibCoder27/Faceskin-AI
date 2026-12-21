"""Optional homemade face packs, chosen conservatively and filtered by skin type and allergies."""
from modules import products
from modules.rules import load_rules

PACK_DAYS = {1: ["Sunday"], 2: ["Wednesday", "Sunday"]}


def build(analysis: dict, profile: dict) -> dict:
    data = load_rules("facepacks.json")
    profile = profile or {}
    ctx = products.context(analysis, profile)
    blocked = products.blocked_words(profile, load_rules("products.json"))

    stops = []
    if profile.get("skin_irritated"):
        stops.append("You said your skin is broken, irritated, sunburnt or you had a recent procedure.")
    if ctx["prescription"]:
        stops.append("You use a doctor-prescribed skin treatment. Ask your doctor before any face pack.")
    if ctx["acne"] in ("moderate", "severe", "very_severe"):
        stops.append("Moderate or severe acne: skip face packs until a dermatologist has seen your skin.")
    base = {"validation_status": data["validation_status"], "never_use": data["never_use"],
            "hard_stops": data["hard_stops"], "patch_test": data["patch_test"],
            "general_steps": data["general_steps"], "skin_type": ctx["skin_type"]}
    if stops:
        return {**base, "recommended": False, "stops": stops, "packs": [], "excluded": [], "schedule": {}}

    kind = ctx["skin_type"]
    packs, excluded = [], []
    for key, pack in data["packs"].items():
        reason = None
        if kind in pack["avoid_for"]:
            reason = f"not suited to {kind} skin"
        elif ctx["sensitive"] and "sensitive" not in pack["suits"]:
            reason = "not suited to sensitive skin"
        elif kind not in pack["suits"]:
            reason = f"not chosen for {kind} skin"
        elif set(pack["allergens"]) & set(profile.get("allergies") or []) or products._hits(pack["ingredient_words"], blocked):
            reason = "contains an ingredient from your allergy answers"
        if reason:
            excluded.append({"name": pack["name"], "reason": reason})
        else:
            packs.append({**pack, "key": key})

    schedule = {}
    if packs:
        main = packs[0]          # one pack a week is enough; the others are alternatives
        schedule = {"pack": main["name"], "key": main["key"], "days": PACK_DAYS[min(2, main["per_week"])]}
    return {**base, "recommended": bool(packs), "stops": [], "packs": packs, "excluded": excluded,
            "schedule": schedule}
