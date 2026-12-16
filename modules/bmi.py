"""Body Mass Index from user-entered height and weight (never from a photo)."""

# Adult reference categories: (upper limit, name)
WHO_CATEGORIES = [(18.5, "Underweight"), (25.0, "Normal range"),
                  (30.0, "Overweight"), (float("inf"), "Obesity")]
# Consensus statement for Asian Indians (Misra et al., JAPI, 2009)
ASIAN_INDIAN_CATEGORIES = [(18.5, "Underweight"), (23.0, "Normal range"),
                           (25.0, "Overweight"), (float("inf"), "Obesity")]

HEIGHT_RANGE_CM = (80, 250)
WEIGHT_RANGE_KG = (10, 300)

LIMITATIONS = [
    "BMI does not measure body fat directly.",
    "Muscular people can have a high BMI without excess fat.",
    "It is not valid during pregnancy.",
    "It should not be used alone to judge health.",
]


def _category(value: float, table: list) -> str:
    return next(name for limit, name in table if value < limit)


def calculate_bmi(height_cm: float, weight_kg: float, age: int) -> dict:
    if not HEIGHT_RANGE_CM[0] <= height_cm <= HEIGHT_RANGE_CM[1]:
        raise ValueError(f"Height must be between {HEIGHT_RANGE_CM[0]} and {HEIGHT_RANGE_CM[1]} cm.")
    if not WEIGHT_RANGE_KG[0] <= weight_kg <= WEIGHT_RANGE_KG[1]:
        raise ValueError(f"Weight must be between {WEIGHT_RANGE_KG[0]} and {WEIGHT_RANGE_KG[1]} kg.")
    if not 5 <= age <= 110:
        raise ValueError("Age must be between 5 and 110 years.")

    value = round(weight_kg / (height_cm / 100) ** 2, 1)
    result = {"bmi": value, "adult": age >= 18, "limitations": LIMITATIONS}

    if age < 18:
        result["category"] = None
        result["info"] = ("Adult BMI categories do not apply under 18 years. A doctor uses "
                          "age-and-sex growth charts for children and teenagers.")
        return result

    result["category"] = _category(value, WHO_CATEGORIES)
    result["category_asian_indian"] = _category(value, ASIAN_INDIAN_CATEGORIES)
    result["info"] = ("Regular activity, balanced meals and enough sleep support a healthy "
                      "weight. Talk to a doctor if your BMI is outside the normal range or "
                      "has changed suddenly.")
    return result
