"""Conservative adjustment of the NEXT week's plan from the person's weekly feedback.

Rules, in plain words:
  * Feedback can only make the plan gentler or safer. It never raises exercise level or session length and
    never adds a stronger skincare product, however many items were ticked.
  * Foods the person marked "not suitable" or typed as disliked are left out next week.
  * Every change is listed (English sentences) so the person can see exactly what was adjusted and why.
Nothing here diagnoses anything. A skin that got worse, or significant irritation, only adds advice to see a doctor.
"""
from modules import questionnaire

CHOICES = {
    "irritation": ("none", "mild", "significant"),
    "exercise": ("too_easy", "right", "too_hard"),
    "meals": ("liked", "mixed", "disliked"),
    "consistency": ("regular", "some", "rarely"),
    "time": ("same", "less"),
    "skin": ("better", "same", "worse", "unsure"),
}


# Wording used in the weekly-review form, reused by the PDF so both show the same sentences.
QUESTIONS = {
    "irritation": "Did any product irritate your skin?", "exercise": "How did the exercise feel?",
    "meals": "How did you like the meals?", "consistency": "How regular were you with the plan?",
    "time": "How much time did you have?", "skin": "Any change in your skin?",
}
LABELS = {
    "irritation": {"none": "No irritation", "mild": "Mild stinging or redness", "significant": "Significant irritation"},
    "exercise": {"too_easy": "Too easy", "right": "About right", "too_hard": "Too hard"},
    "meals": {"liked": "Liked them", "mixed": "Mixed", "disliked": "Disliked many"},
    "consistency": {"regular": "Most days", "some": "Some days", "rarely": "Rarely"},
    "time": {"same": "Enough", "less": "Less than planned"},
    "skin": {"better": "Looks better", "same": "About the same", "worse": "Looks worse", "unsure": "Not sure"},
}


def parse_feedback(form) -> dict:
    """Only known choices are kept; anything else is ignored."""
    out = {}
    for key, allowed in CHOICES.items():
        value = (form.get(key) or "").strip()
        if value in allowed:
            out[key] = value
    foods = [w.strip().lower() for w in (form.get("disliked_foods") or "").replace(";", ",").split(",")]
    foods = [w[:40] for w in foods if w][:8]
    if foods:
        out["disliked_foods"] = foods
    return out


def _one_step_shorter(minutes: int) -> int:
    smaller = [m for m in questionnaire.MINUTES if m < minutes]
    return smaller[-1] if smaller else minutes


def adjust(profile: dict, feedback: dict, unsuitable: list) -> tuple:
    """Return (new profile, [sentences]). `unsuitable` is [(kind, detail)] for items marked not suitable."""
    profile = dict(profile)
    feedback = feedback or {}
    notes = []

    irritation = feedback.get("irritation")
    if irritation in ("mild", "significant"):
        profile["sensitivity"] = "yes"
        notes.append("You reported skin irritation, so next week's routine treats your skin as sensitive: "
                     "fragrance-free products and a patch test first.")
    if irritation == "significant":
        profile["skin_irritated"] = True
        notes.append("Face packs are switched off next week. If the irritation does not settle, please see a doctor.")
    if feedback.get("skin") == "worse":
        notes.append("You said your skin got worse. Nothing stronger was added. Please see a dermatologist if it continues.")

    unsuitable_exercise = [d for kind, d in unsuitable if kind in ("Exercise", "Rest")]
    if feedback.get("exercise") == "too_hard" or len(unsuitable_exercise) >= 2:
        profile["experience"] = "beginner"
        profile["minutes"] = _one_step_shorter(int(profile.get("minutes") or 30))
        notes.append("Exercise felt too hard, so next week is gentler and each session is a little shorter.")
    elif feedback.get("exercise") == "too_easy":
        notes.append("You said exercise felt easy. Levels are never raised automatically: "
                     "change your fitness level in your answers if you want more.")
    if feedback.get("time") == "less":
        profile["minutes"] = min(int(profile.get("minutes") or 30), 20)
        notes.append("You have less time, so sessions are capped at 20 minutes.")

    dislikes = list(profile.get("dislikes") or [])
    added = []
    for word in feedback.get("disliked_foods", []):
        if word not in dislikes:
            dislikes.append(word)
            added.append(word)
    for kind, detail in unsuitable:
        if kind != "Meal":
            continue
        for food in (detail or "").split(", "):
            food = food.strip().lower()
            if food and food not in dislikes and food != "no safe option found":
                dislikes.append(food)
                added.append(food)
    if added:
        profile["dislikes"] = dislikes
        notes.append("Foods you disliked or marked not suitable are left out: " + ", ".join(added) + ".")
    if feedback.get("consistency") == "rarely":
        notes.append("You found the plan hard to follow. Pick just two or three items a day to start with.")
    return profile, notes
