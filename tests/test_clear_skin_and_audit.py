"""Clear skin must not receive an acne grade; training and app preprocessing must match;
the test set must stay out of training.

Stand-in predictions are used for the model (no trained acne model exists yet). The
astronaut photo is a real face with no visible acne.
"""
import inspect

import cv2
import numpy as np

from modules import classifier_base, clear_skin_check, pipeline, preprocessing, skincare
from modules.classifier_base import SkinModel
from training import common
from tests.conftest import png_bytes

CONFIDENT_SEVERE = {"available": True, "label": "very_severe", "confidence": 99.0,
                    "uncertain": False, "probabilities": {"very_severe": 99.0, "severe": 1.0},
                    "notes": []}


def skin_patch(spots=0):
    image = np.full((200, 200, 3), (150, 170, 205), np.uint8)       # smooth skin-like BGR
    rng = np.random.default_rng(0)
    for _ in range(spots):
        x, y = rng.integers(30, 170, 2)
        cv2.circle(image, (int(x), int(y)), 4, (110, 110, 215), -1)    # small red spot
    mask = np.full((200, 200), 255, np.uint8)
    return image, {"left_cheek": mask}


def test_smooth_skin_has_no_spot_evidence_and_red_spots_have():
    image, masks = skin_patch(0)
    assert clear_skin_check.spot_evidence(image, masks)["evidence"] is False
    image, masks = skin_patch(8)
    assert clear_skin_check.spot_evidence(image, masks)["spots"] >= clear_skin_check.MIN_SPOTS


def test_confident_grade_is_withheld_without_spot_evidence():
    """99% confidence does not matter: the grade needs independent spot evidence."""
    shown = clear_skin_check.apply_gate(dict(CONFIDENT_SEVERE), {"spots": 0, "needed": 3, "evidence": False})
    assert shown["available"] is False and shown["withheld"] is True
    assert "label" not in shown and "cannot recognise clear skin" in shown["message"]


def test_grade_with_spot_evidence_carries_the_assumption_note():
    shown = clear_skin_check.apply_gate(dict(CONFIDENT_SEVERE), {"spots": 5, "needed": 3, "evidence": True})
    assert shown["label"] == "very_severe"
    assert clear_skin_check.ASSUMPTION_NOTE in shown["notes"]


def test_missing_model_is_left_unchanged():
    unavailable = {"available": False, "message": "Acne severity model not available"}
    assert clear_skin_check.apply_gate(unavailable, {"evidence": False}) == unavailable


def test_real_clear_face_gets_no_grade_even_from_a_confident_model(photo, small_face_allowed, monkeypatch):
    from modules.acne_classifier import acne_model
    monkeypatch.setattr(acne_model, "predict", lambda face: dict(CONFIDENT_SEVERE))
    result = pipeline.analyse(png_bytes(photo), "astronaut.png")
    assert result["acne"]["available"] is False and result["acne"]["withheld"] is True
    routine = skincare.build_routine(result, {"acne_level": "mild"})
    assert (routine["acne"], routine["acne_source"]) == ("mild", "self-reported")
    assert skincare.build_routine(result, {})["acne"] == "unknown"


def test_self_reported_none_beats_a_confident_model_grade():
    analysis = {"acne": dict(CONFIDENT_SEVERE)}
    routine = skincare.build_routine(analysis, {"acne_level": "none"})
    assert (routine["acne"], routine["acne_source"]) == ("none", "self-reported")


def test_training_and_app_prepare_pixels_identically(tmp_path, monkeypatch, photo):
    """Same picture -> identical array through the training loader and the app's predict()."""
    path = tmp_path / "face.png"
    cv2.imwrite(str(path), photo)
    trained_on, _, _ = common.load_images([(path, "mild", "g")], ["mild", "moderate"], crop_faces=False)

    seen = {}

    class Stub:
        input_shape, output_shape = (None, 224, 224, 3), (None, 2)

        def predict(self, batch, verbose=0):
            seen["batch"] = batch
            return np.array([[0.5, 0.5]])

    monkeypatch.setattr(classifier_base, "_load_model", lambda *a: Stub())
    (tmp_path / "model.keras").write_bytes(b"x")
    (tmp_path / "metadata.json").write_text(
        '{"classes": ["mild", "moderate"], "image_size": 224}', encoding="utf-8")
    SkinModel(tmp_path, "Acne", ("mild", "moderate")).predict(photo)
    assert seen["batch"].dtype == np.float32 and seen["batch"].shape == (1, 224, 224, 3)
    assert np.array_equal(seen["batch"][0], trained_on[0].astype(np.float32))
    assert 0 <= seen["batch"].min() and seen["batch"].max() <= 255      # pixel scaling is inside the model


def test_training_function_never_touches_the_test_set():
    source = inspect.getsource(common.train_model) + inspect.getsource(common.class_weights)
    assert '"test"' not in source and "'test'" not in source
    assert "x_val" not in inspect.getsource(common.evaluate)       # evaluate() sees only what it is given
    finish = inspect.getsource(common.finish)
    assert finish.index("fit_temperature") < finish.index('["test"]')   # calibrate on validation first
    assert "fit_temperature(model.predict(x_val" in finish
