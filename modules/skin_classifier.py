"""Skin type (oily / dry / normal) with a MobileNetV2 transfer-learning model."""
import config
from modules.classifier_base import SkinModel

CLASSES = ("dry", "normal", "oily")

skin_type_model = SkinModel(config.SKIN_MODEL_DIR, "Skin type", CLASSES)
