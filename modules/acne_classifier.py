"""Acne severity grading with an EfficientNetB0 transfer-learning model.

The grades are the four ACNE04 levels (Hayashi criterion). "none" is used
only if a model was trained with properly labelled clear-skin photos.
Only an overall grade is given; spots are not marked or counted.
"""
import config
from modules.classifier_base import SkinModel

CLASSES = ("none", "mild", "moderate", "severe", "very_severe")

acne_model = SkinModel(config.ACNE_MODEL_DIR, "Acne severity", CLASSES)

# Experimental V2 candidate (ordinal EfficientNetB0). Developer-only: see config.EXPERIMENTAL_ACNE_V2.
acne_v2_model = SkinModel(config.ACNE_V2_DIR, "Acne V2 (experimental)", CLASSES)


def experimental_v2(model_face, v1_result: dict, evidence: dict):
    """Side-by-side V2 result for developers, or None when the switch is off.

    It is a separate result: it is never put in analysis["acne"], so the questionnaire, the
    plan, the PDF and the accept/reject step keep using V1 only. The same clear-skin spot
    check gates it, and the confidence threshold is the one stored with the model.
    """
    if not config.EXPERIMENTAL_ACNE_V2:
        return None
    from modules import clear_skin_check
    result = clear_skin_check.apply_gate(acne_v2_model.predict(model_face), evidence)
    result = {**result, "experimental": True, "used_for_advice": False}
    if result.get("available"):
        result["agrees_with_v1"] = bool(v1_result.get("available") and v1_result.get("label") == result["label"])
    return result
