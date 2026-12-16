"""Acne severity grading with an EfficientNetB0 transfer-learning model.

The grades are the four ACNE04 levels (Hayashi criterion). "none" is used
only if a model was trained with properly labelled clear-skin photos.
Only an overall grade is given; spots are not marked or counted.
"""
import config
from modules.classifier_base import SkinModel

CLASSES = ("none", "mild", "moderate", "severe", "very_severe")

acne_model = SkinModel(config.ACNE_MODEL_DIR, "Acne severity", CLASSES)
