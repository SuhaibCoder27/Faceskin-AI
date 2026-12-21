"""Skincare product guidance and the morning / night routine built from it.

It recommends product *types* and ingredients, never a medicine and never an invented brand.
"""
from modules.rules import load_rules
from modules.skincare import ACNE_GRADES, SKIN_TYPES, build_routine, resolve_condition

ACNE_PRESENT = ("mild", "moderate", "severe", "very_severe")
PRIORITY = ("dark_spots", "oiliness", "dryness", "uneven_tone", "redness", "pores", "fine_lines", "acne")
CONCERN_NOTES = {
    "dark_circles": "Dark circles: no product is recommended. Sleep, sun protection and patience help; "
                    "if they bother you or appear suddenly, ask a doctor.",
    "pores": "Pores: size is mostly genetic and cannot be shrunk. Gentle cleansing and daily sunscreen are enough.",
    "fine_lines": "Fine lines: daily sunscreen and moisturiser are the basics. Do not buy anti-ageing products on a photo's advice.",
    "redness": "Redness: keep the routine gentle and use lukewarm water. If it burns, flushes often or does not settle, see a doctor.",
    "acne": "Acne: do not squeeze spots. Ask a pharmacist or dermatologist before using any acne product.",
    "dark_spots": "Dark spots fade slowly. Sunscreen every morning matters most; see a doctor for marks that change.",
    "uneven_tone": "Uneven tone improves slowly with daily sunscreen and patience.",
}


def blocked_words(profile: dict, data: dict) -> set:
    """Ingredient words the person must avoid (their allergies, plus anything they typed)."""
    mapping = data["allergy_ingredient_map"]
    blocked = {w for key in profile.get("allergies") or [] for w in mapping.get(key, [])}
    return blocked | set(profile.get("other_allergies") or [])


def _hits(texts, blocked: set) -> list:
    return sorted({w for t in texts for w in blocked if w and w in t.lower()})


def context(analysis: dict, profile: dict) -> dict:
    profile = profile or {}
    skin_type, skin_source = resolve_condition(analysis, profile, "skin_type", "skin_type", SKIN_TYPES)
    acne, acne_source = resolve_condition(analysis, profile, "acne", "acne_level", ACNE_GRADES)
    return {"skin_type": skin_type, "skin_source": skin_source, "acne": acne, "acne_source": acne_source,
            "sensitive": profile.get("sensitivity") == "yes",
            "prescription": "prescription" in (profile.get("existing_products") or []),
            "active_in_use": "active" in (profile.get("existing_products") or []),
            "budget_low": profile.get("budget") == "low"}


def _core(key, item, ctx, blocked, existing):
    kind = ctx["skin_type"]
    look_for = [i for i in item["look_for"][kind] if not _hits([i], blocked)]
    avoid = list(item["avoid"])
    precautions = list(item["precautions"])
    formulation = item["formulation"][kind]
    if ctx["sensitive"]:
        avoid += ["fragrance", "alcohol denat.", "essential oils"]
        precautions.append("Sensitive skin: patch test on the inner arm for 3 days before first use.")
        if item.get("sensitive_note"):
            precautions.append(item["sensitive_note"])
    note = None
    if key in existing:
        note = ("You already use one. Keep it if your skin feels comfortable and it has none of the "
                "ingredients to avoid; there is no need to buy another.")
    if _hits(item["look_for"][kind] + item["avoid"], blocked):
        note = (note + " " if note else "") + "Check the label for your allergy ingredients before buying."
    return {"key": key, "kind": "core", "name": item["name"], "formulation": formulation,
            "look_for": look_for, "avoid": avoid, "why": item["why"], "how": item["how"],
            "order": item["order"], "when": item["when"], "frequency": item["frequency"],
            "precautions": precautions, "note": note, "already_have": key in existing}


def _choose_serum(data, ctx, concerns, blocked):
    """At most one optional serum. Returns (serum or None, list of reasons nothing else was added)."""
    reasons, flags = [], set()
    for flag, on in (("sensitive", ctx["sensitive"]), ("prescription", ctx["prescription"]),
                     ("active_in_use", ctx["active_in_use"]), ("budget_low", ctx["budget_low"])):
        if on:
            flags.add(flag)
    ordered = [c for c in PRIORITY if c in concerns]
    for concern in ordered:
        for key, item in data["optional"].items():
            if concern not in item["for_concerns"]:
                continue
            stopped = flags & set(item["skip_if"])
            if stopped:
                reasons.append(f"{item['name']} skipped: {', '.join(sorted(s.replace('_', ' ') for s in stopped))}.")
                continue
            if _hits(item["ingredient_words"], blocked):
                reasons.append(f"{item['name']} skipped because of your allergy answers.")
                continue
            return {**item, "key": key, "kind": "optional"}, reasons
    return None, reasons


def build(analysis: dict, profile: dict) -> dict:
    data = load_rules("products.json")
    profile = profile or {}
    ctx = context(analysis, profile)
    blocked = blocked_words(profile, data)
    existing = set(profile.get("existing_products") or [])
    concerns = set(profile.get("concerns") or [])
    if ctx["acne"] in ACNE_PRESENT:
        concerns.add("acne")

    products = [_core(k, v, ctx, blocked, existing) for k, v in data["core"].items()]
    serum, skipped = _choose_serum(data, ctx, concerns, blocked)
    cleanser, moisturiser, sunscreen = products
    steps_am = [("Cleanse", cleanser), ("Moisturise", moisturiser), ("Sunscreen", sunscreen)]
    steps_pm = [("Cleanse", cleanser), ("Moisturise", moisturiser)]
    serum_item = None
    if serum:
        serum_item = {"key": serum["key"], "kind": "optional", "name": serum["name"],
                      "formulation": serum["formulation"], "look_for": serum["look_for"],
                      "avoid": serum["avoid"], "why": serum["why"], "how": serum["how"],
                      "order": serum["order"], "when": serum["when"], "frequency": serum["frequency"],
                      "precautions": serum["precautions"], "note": "Optional. Skip it if you want a minimal routine.",
                      "already_have": False}
        products.append(serum_item)
        slot = steps_am if serum["key"] == "vitamin_c" else steps_pm
        slot.insert(1, ("Optional serum", serum_item))

    def routine(steps, extra_first=None):
        rows = []
        if extra_first:
            rows.append(extra_first)
        for step, product in steps:
            wait = " Wait about a minute before the next step." if product["kind"] == "optional" else ""
            rows.append({"step": step, "product": product["name"].replace(" (optional)", ""), "formulation": product["formulation"],
                         "how": product["how"] + wait})
        for number, row in enumerate(rows, 1):
            row["number"] = number
        return rows

    morning = routine(steps_am)
    night = routine(steps_pm, {"step": "Remove", "product": "Sunscreen and make-up",
                               "formulation": "Your cleanser, or a gentle oil or micellar cleanser if you wear make-up or water-resistant sunscreen",
                               "how": "Remove first, then cleanse again with your normal cleanser."})

    notes = [CONCERN_NOTES[c] for c in PRIORITY + ("dark_circles",) if c in concerns and c in CONCERN_NOTES]
    if ctx["prescription"]:
        notes.insert(0, "You use a doctor-prescribed treatment: follow your doctor's routine first and ask before adding anything.")
    if ctx["acne"] in ACNE_PRESENT:
        notes.append(data["acne_pharmacist_note"])
    if blocked:
        notes.append("Allergy ingredients to look for on every label: " + ", ".join(sorted(blocked)) + ".")

    base = build_routine(analysis, profile)       # the existing rule-based routine (tips, doctor advice)
    return {
        **ctx, "products": products, "morning": morning, "night": night, "notes": notes,
        "skipped": list(dict.fromkeys(skipped)), "not_included": data["not_included"],
        "avoid_combinations": data["avoid_combinations"], "examples_note": data["examples_note"],
        "tips": base["tips"] + base["sensitive_tips"], "hygiene": base["hygiene"],
        "precautions": base["precautions"], "dermatologist": base["dermatologist"],
        "see_doctor": base["see_doctor"], "validation_status": data["validation_status"],
        "timing": {"morning": "After waking and, if you exercise in the morning, after you have washed up.",
                   "night": "About 30 to 45 minutes before bed."},
    }
