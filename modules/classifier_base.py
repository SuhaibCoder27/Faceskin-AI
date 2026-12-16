"""Shared code for loading a trained CNN and making a prediction.

A model is "available" only when both files exist in its folder:
    model.keras      - the trained network (made by training)
    metadata.json    - class names and settings used during training
Before use the files are checked against each other. If anything does not
match, no prediction is shown. Nothing is ever guessed.
"""
import json
import logging
from functools import lru_cache
from pathlib import Path

import numpy as np

import config
from modules import preprocessing

log = logging.getLogger("faceskin")


class ModelError(ValueError):
    """The model files exist but cannot be trusted."""


class SkinModel:
    def __init__(self, folder: Path, name: str, allowed_classes: tuple):
        self.folder = folder
        self.name = name
        self.allowed_classes = allowed_classes

    @property
    def model_path(self) -> Path:
        return self.folder / "model.keras"

    @property
    def metadata_path(self) -> Path:
        return self.folder / "metadata.json"

    def is_available(self) -> bool:
        return self.model_path.exists() and self.metadata_path.exists()

    def unavailable(self, message: str = None) -> dict:
        return {"available": False, "message": message or f"{self.name} model not available"}

    def load(self):
        """Return (model, metadata). Raises ModelError if they do not match."""
        metadata = read_metadata(self.metadata_path, self.allowed_classes)
        labels_file = self.folder / "class_labels.json"
        if labels_file.exists():
            if json.loads(labels_file.read_text(encoding="utf-8")) != metadata["classes"]:
                raise ModelError("class_labels.json and metadata.json disagree")
        # The file time is part of the cache key, so a retrained model is picked up.
        model = _load_model(str(self.model_path), self.model_path.stat().st_mtime_ns)
        size = metadata["image_size"]
        if tuple(model.input_shape[1:]) != (size, size, 3):
            raise ModelError(f"model expects input {model.input_shape[1:]}, metadata says {size}")
        if model.output_shape[-1] != len(metadata["classes"]):
            raise ModelError("number of model outputs differs from number of classes")
        return model, metadata

    def predict(self, face_bgr: np.ndarray) -> dict:
        """Predict from a cropped face image (BGR)."""
        if not self.is_available():
            return self.unavailable()
        try:
            model, metadata = self.load()
            batch = preprocessing.to_model_input(face_bgr, metadata["image_size"])
            probabilities = model.predict(batch[np.newaxis].astype(np.float32), verbose=0)[0]
            probabilities = calibrate(probabilities, metadata.get("temperature", 1.0))
        except Exception:
            log.exception("%s model failed", self.name)
            return self.unavailable(f"{self.name} model could not be loaded")

        result = interpret(probabilities, metadata["classes"],
                           metadata.get("confidence_threshold", config.CONFIDENCE_THRESHOLD))
        result["classes"] = metadata["classes"]
        result["notes"] = metadata.get("notes", [])
        return result


def read_metadata(path: Path, allowed_classes: tuple) -> dict:
    metadata = json.loads(Path(path).read_text(encoding="utf-8"))
    classes, size = metadata.get("classes"), metadata.get("image_size")
    if not isinstance(classes, list) or len(classes) < 2 or len(set(classes)) != len(classes):
        raise ModelError("metadata has no valid class list")
    if any(c not in allowed_classes for c in classes):
        raise ModelError(f"unexpected class names: {classes}")
    if not isinstance(size, int) or not 32 <= size <= 1024:
        raise ModelError("metadata has no valid image size")
    saved = metadata.get("preprocessing")
    if saved is not None and saved != preprocessing.CONFIG:
        raise ModelError("model was trained with different image preparation than the app uses")
    temperature = metadata.get("temperature", 1.0)
    if not isinstance(temperature, (int, float)) or not 0.05 <= temperature <= 20:
        raise ModelError("metadata has an invalid temperature")
    return metadata


def calibrate(probabilities, temperature: float) -> np.ndarray:
    """Temperature scaling: makes an over-confident network less sure.

    The temperature is measured on the validation set during training.
    """
    probabilities = np.asarray(probabilities, dtype=np.float64)
    if not np.isfinite(probabilities).all() or (probabilities < 0).any():
        raise ModelError("model produced invalid numbers")
    scaled = np.power(np.clip(probabilities, 1e-12, 1.0), 1.0 / temperature)
    return scaled / scaled.sum()


def interpret(probabilities, classes: list, threshold: float = None) -> dict:
    """Turn network output into a result, marking low confidence."""
    threshold = config.CONFIDENCE_THRESHOLD if threshold is None else threshold
    best = int(np.argmax(probabilities))
    confidence = float(probabilities[best])
    return {
        "available": True,
        "label": classes[best],
        "confidence": round(confidence * 100, 1),
        "uncertain": confidence < threshold,
        "probabilities": {c: round(float(p) * 100, 1) for c, p in zip(classes, probabilities)},
    }


@lru_cache(maxsize=4)
def _load_model(model_path: str, _modified: int):
    from tensorflow import keras   # imported only when a model really exists

    # safe_mode blocks model files that try to run their own Python code.
    return keras.models.load_model(model_path, compile=False, safe_mode=True)
