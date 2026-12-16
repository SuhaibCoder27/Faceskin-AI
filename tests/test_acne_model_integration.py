"""The trained ACNE04 EfficientNet model exported from Colab, checked against the app.

These tests use the real files in models/acne and evaluation/acne. Nothing here
re-trains or re-scores the model on the full test set (that is training/evaluate_models.py).
"""
import json

import numpy as np
import pytest

import config
from modules import classifier_base, clear_skin_check, diet, lifestyle, model_performance, preprocessing, skincare
from modules.acne_classifier import acne_model
from modules.report_generator import create_report

MODEL_DIR = config.ACNE_MODEL_DIR
EVAL_DIR = config.BASE_DIR / "evaluation" / "acne"

pytestmark = pytest.mark.skipif(not acne_model.is_available(), reason="acne model not exported")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_exported_files_are_consistent():
    metadata = load_json(MODEL_DIR / "metadata.json")
    labels = load_json(MODEL_DIR / "class_labels.json")
    saved = load_json(MODEL_DIR / "preprocessing.json")
    assert labels == metadata["classes"] == ["mild", "moderate", "severe", "very_severe"]
    assert saved == preprocessing.CONFIG == metadata["preprocessing"]
    assert metadata["dataset"].startswith("ACNE04")


def test_model_loads_and_shapes_match_labels():
    model, metadata = acne_model.load()
    assert tuple(model.input_shape[1:]) == (224, 224, 3)
    assert model.output_shape[-1] == len(metadata["classes"]) == 4


def test_prediction_is_a_valid_calibrated_distribution():
    rng = np.random.default_rng(1)
    face = rng.integers(0, 255, (300, 260, 3), dtype=np.uint8)
    result = acne_model.predict(face)
    assert result["available"] and result["label"] in result["classes"]
    assert sum(result["probabilities"].values()) == pytest.approx(100, abs=0.5)
    assert set(result["probabilities"]) == {"mild", "moderate", "severe", "very_severe"}
    assert isinstance(result["uncertain"], bool)


def test_low_confidence_is_marked_uncertain():
    metadata = load_json(MODEL_DIR / "metadata.json")
    flat = classifier_base.interpret(np.array([0.3, 0.3, 0.2, 0.2]), metadata["classes"],
                                     metadata["confidence_threshold"])
    assert flat["uncertain"]
    sure = classifier_base.interpret(np.array([0.05, 0.9, 0.03, 0.02]), metadata["classes"],
                                     metadata["confidence_threshold"])
    assert not sure["uncertain"] and sure["label"] == "moderate"


def test_uncertain_result_falls_back_to_self_report_and_none_always_wins():
    uncertain = {"available": True, "label": "severe", "uncertain": True, "confidence": 40}
    assert skincare.resolve_condition({"acne": uncertain}, {"acne_level": "mild"},
                                      "acne", "acne_level", skincare.ACNE_GRADES) == ("mild", "self-reported")
    confident = {"available": True, "label": "severe", "uncertain": False, "confidence": 90}
    assert skincare.resolve_condition({"acne": confident}, {"acne_level": "none"},
                                      "acne", "acne_level", skincare.ACNE_GRADES) == ("none", "self-reported")


@pytest.mark.parametrize("grade", ["mild", "moderate", "severe", "very_severe"])
def test_every_model_grade_reaches_skincare_and_diet(grade):
    analysis = {"acne": {"available": True, "label": grade, "uncertain": False, "confidence": 80}}
    routine = skincare.build_routine(analysis, {})
    assert routine["acne"] == grade and routine["acne_source"] == "model prediction"
    plan = diet.build_plan({"age": 22, "diet_type": "vegetarian"}, analysis)
    assert any("Acne" in note and grade.replace("_", " ") in note for note in plan.get("notes", []))


def test_clear_skin_check_stays_experimental_and_is_shown():
    # the gate still withholds a grade when no spots are found
    result = {"available": True, "label": "severe", "confidence": 99, "uncertain": False, "notes": []}
    withheld = clear_skin_check.apply_gate(result, {"spots": 0, "needed": 3, "evidence": False})
    assert withheld["available"] is False and withheld["withheld"]
    assert "no clear-skin class" in clear_skin_check.ASSUMPTION_NOTE


def test_performance_summary_matches_exported_metrics_file():
    metrics = load_json(EVAL_DIR / "test_metrics.json")
    performance = model_performance.acne_performance()
    assert performance["images"] == metrics["images"] == 284
    assert performance["accuracy"] == round(metrics["accuracy"] * 100, 1)
    assert performance["macro_f1"] == round(metrics["macro_f1"] * 100, 1)
    confusion = np.array(metrics["confusion_matrix"])
    assert confusion.sum() == metrics["images"]
    assert np.trace(confusion) / confusion.sum() == pytest.approx(metrics["accuracy"])
    for index, name in enumerate(metrics["per_class"]):
        assert confusion[index].sum() == metrics["per_class"][name]["support"]


def test_performance_is_none_when_metrics_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    assert model_performance.acne_performance() is None


def analysis_with_acne(photo, acne):
    import cv2
    image = cv2.resize(photo, (64, 64))
    ok, buf = cv2.imencode(".jpg", image)
    import base64
    url = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()
    zero = {"redness": 0, "shine": 0, "texture": 0, "roughness": 0, "brightness": 0}
    return {"quality": {"sharpness": 100, "brightness": 120}, "features": {"forehead": zero},
            "skin_type": {"available": False, "message": "n/a"}, "acne": acne, "warnings": [],
            "image": url, "image_width": 64, "image_height": 64}


def test_pdf_report_includes_acne_grade_accuracy_and_spot_check(photo):
    acne = {"available": True, "label": "moderate", "confidence": 72.0, "uncertain": False,
            "probabilities": {}, "notes": [clear_skin_check.ASSUMPTION_NOTE],
            "spot_check": {"spots": 5, "needed": 3, "evidence": True}}
    routine = skincare.build_routine({"acne": acne}, {})
    plan = diet.build_plan({"age": 22, "diet_type": "vegetarian"}, {"acne": acne})
    pdf = create_report(analysis_with_acne(photo, acne), routine, plan, None, lifestyle.build_guidance({}), None)
    assert pdf.getvalue().startswith(b"%PDF")
