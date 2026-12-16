"""Wellness guidance based only on what the user reports (never on the photo)."""
from modules.rules import load_rules


def build_guidance(profile: dict) -> dict:
    rules = load_rules("lifestyle_rules.json")
    profile = profile or {}
    personal = []

    hours, age = profile.get("sleep_hours"), profile.get("age")
    if hours is not None:
        minimum = 8 if age and age < 18 else 7
        if hours < minimum:
            personal.append(f"You reported {hours:g} hours of sleep. Try to get at least {minimum} hours.")
        else:
            personal.append(f"You reported {hours:g} hours of sleep. Keep a regular sleep time.")

    water = profile.get("water_glasses")
    if water is not None and water < 6:
        personal.append(f"You reported {water:g} glasses of water a day. Try adding one glass with each meal.")

    if profile.get("stress_level") == "high":
        personal.append("You reported high stress. Try daily breathing or a walk, and talk to "
                        "someone you trust or a professional.")

    outdoor = profile.get("outdoor_hours")
    if outdoor is not None and outdoor >= 2:
        personal.append("You spend 2 or more hours outdoors: carry sunscreen to reapply and use shade.")

    return {
        "personal": personal,
        "sections": rules["sections"],
        "daily_routine": rules["daily_routine"],
        "checklist": rules["checklist"],
        "source": rules["source"],
        "validation_status": rules["validation_status"],
    }
