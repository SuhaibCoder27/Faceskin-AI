"""Model loading, preprocessing, class mapping and uncertainty.

The tiny network below is untrained. It only tests the loading code and is
never saved into models/.
"""
import json

import cv2
import numpy as np
import pytest

from modules import classifier_base, preprocessing
from modules.classifier_base import SkinModel, calibrate, interpret

CLASSES = ("dry", "normal", "oily")


def save_model(folder, outputs=3, size=32, metadata=None, labels=None):
    from tensorflow import keras
    model = keras.Sequential([keras.Input((size, size, 3)),
                              keras.layers.GlobalAveragePooling2D(),
                              keras.layers.Dense(outputs, activation="softmax",
                                                 kernel_initializer="zeros")])
    model.save(folder / "model.keras")
    info = {"classes": list(CLASSES), "image_size": size, **(metadata or {})}
    (folder / "metadata.json").write_text(json.dumps(info), encoding="utf-8")
    if labels:
        (folder / "class_labels.json").write_text(json.dumps(labels), encoding="utf-8")
    return SkinModel(folder, "Skin type", CLASSES)


FACE = np.full((200, 160, 3), 128, np.uint8)


def test_missing_model_files_give_no_prediction(tmp_path):
    result = SkinModel(tmp_path, "Skin type", CLASSES).predict(FACE)
    assert result == {"available": False, "message": "Skin type model not available"}


def test_saved_model_loads_and_uncertain_result_is_marked(tmp_path):
    result = save_model(tmp_path, metadata={"notes": ["a limit"]}).predict(FACE)
    assert result["available"] and result["uncertain"]      # three equal classes
    assert result["classes"] == list(CLASSES) and result["notes"] == ["a limit"]


@pytest.mark.parametrize("options", [
    {"outputs": 4},                                           # wrong output count
    {"metadata": {"image_size": 64}},                        # wrong input size
    {"metadata": {"classes": ["dry", "normal", "greasy"]}},  # unknown class name
    {"metadata": {"temperature": 0}},
    {"labels": ["oily", "normal", "dry"]},                   # order disagrees
])
def test_inconsistent_model_files_are_refused(tmp_path, options):
    result = save_model(tmp_path, **options).predict(FACE)
    assert not result["available"] and "could not be loaded" in result["message"]


def test_damaged_model_file_is_refused(tmp_path):
    model = save_model(tmp_path)
    model.model_path.write_bytes(b"not a model")
    assert not model.predict(FACE)["available"]


def test_class_mapping_follows_metadata_order():
    result = interpret([0.1, 0.2, 0.7], ["dry", "normal", "oily"])
    assert result["label"] == "oily" and result["confidence"] == 70.0
    assert not result["uncertain"]
    assert result["probabilities"] == {"dry": 10.0, "normal": 20.0, "oily": 70.0}


def test_temperature_lowers_confidence_but_keeps_the_winner():
    scaled = calibrate([0.9, 0.07, 0.03], 2.0)
    assert scaled.argmax() == 0 and scaled[0] < 0.9
    assert scaled.sum() == pytest.approx(1.0)
    with pytest.raises(classifier_base.ModelError):
        calibrate([float("nan"), 0.5, 0.5], 1.0)


def test_preprocessing_gives_rgb_of_the_model_size():
    blue = np.zeros((300, 200, 3), np.uint8)
    blue[:, :, 0] = 255                                       # BGR blue
    prepared = preprocessing.to_model_input(blue, 224)
    assert prepared.shape == (224, 224, 3) and prepared.dtype == np.uint8
    assert tuple(prepared[0, 0]) == (0, 0, 255)              # now RGB


def test_training_and_app_crop_the_same_face(photo, small_face_allowed, monkeypatch):
    from modules import pipeline
    from modules.skin_classifier import skin_type_model
    seen = []
    monkeypatch.setattr(skin_type_model, "predict",
                        lambda face: seen.append(face) or skin_type_model.unavailable())
    pipeline.analyse(cv2.imencode(".png", photo)[1].tobytes(), "a.png")
    assert np.array_equal(seen[0], preprocessing.face_for_model(photo))


def test_no_face_gives_no_model_crop():
    assert preprocessing.face_for_model(FACE) is None
