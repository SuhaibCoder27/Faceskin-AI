"""The trained skin type model exported from Colab, checked against the app.

Uses the real files in models/ and evaluation/. The photo is the project's one test portrait,
with the size and blur limits relaxed: this shows the parts work together, not that any result
is right.
"""
import io
import json

import pytest

import config
from modules import model_performance, preprocessing, skincare
from modules.acne_classifier import acne_model
from modules.skin_classifier import skin_type_model
from conftest import png_bytes, sign_in

MODEL_DIR = config.SKIN_MODEL_DIR
EVAL_DIR = config.BASE_DIR / "evaluation" / "skin_type"

pytestmark = pytest.mark.skipif(not skin_type_model.is_available(), reason="skin type model not exported")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_exported_files_are_consistent():
    metadata = load_json(MODEL_DIR / "metadata.json")
    assert load_json(MODEL_DIR / "class_labels.json") == metadata["classes"] == ["dry", "normal", "oily"]
    assert load_json(MODEL_DIR / "preprocessing.json") == preprocessing.CONFIG == metadata["preprocessing"]
    assert metadata["images"] == {"train": 725, "validation": 156, "test": 156}
    assert metadata["backbone"] == "mobilenet" and metadata["face_crop"] is True
    assert any("Experimental" in note for note in metadata["notes"])


def test_model_loads_and_matches_the_labels():
    model, metadata = skin_type_model.load()
    assert tuple(model.input_shape[1:]) == (224, 224, 3)
    assert model.output_shape[-1] == len(metadata["classes"]) == 3


def test_independent_rescoring_agrees_with_colab():
    report = load_json(EVAL_DIR / "rescore" / "rescore_report.json")
    colab = load_json(EVAL_DIR / "test_metrics.json")
    assert report["test"]["images"] == colab["images"] == 156
    compared = report["comparison_with_colab"]
    # Face crops differ a little between computers: near-tied photos may flip, nothing else may.
    assert compared["disagreements_on_photos_used_whole"] == 0
    assert compared["max_confidence_difference_by_input"]["used_whole"] <= 0.0011
    assert compared["max_confidence_difference"] < 0.05
    assert abs(compared["accuracy_difference"]) < 0.05


def test_shown_performance_is_the_measured_one_with_its_weakness():
    performance = model_performance.skin_performance()
    assert performance["accuracy"] == round(load_json(EVAL_DIR / "test_metrics.json")["accuracy"] * 100, 1)
    assert performance["baseline"] == 41.0
    assert "unreliable" in performance["summary"] and "never confident enough" in performance["summary"]


def test_both_models_work_through_the_whole_app(photo, small_face_allowed, monkeypatch):
    import app as app_module
    app_module.app.config["TESTING"] = True
    client = sign_in(app_module.app.test_client())
    client.get("/")
    with client.session_transaction() as session:
        token = session["csrf"]

    def post(url, data):
        return client.post(url, data={"csrf_token": token, **data})

    answer = post("/analyse", {"consent": "yes", "image": (io.BytesIO(png_bytes(photo)), "a.png")})
    assert answer.get_json() == {"redirect": "/results"}
    with client.session_transaction() as session:
        analysis = app_module.session_store.get(session["sid"])["analysis"]
    skin = analysis["skin_type"]
    assert skin["available"] and skin["needs_confirmation"] and acne_model.is_available()
    assert skin["label"] in ("dry", "normal", "oily")
    assert sum(skin["probabilities"].values()) == pytest.approx(100, abs=0.2)
    # the fixture's fringe covers the forehead, so it is reported as not measured instead of being averaged in
    assert len(analysis["features"]) == 4 and set(analysis["unavailable"]) == {"forehead"}
    assert "available" in analysis["acne"]

    results = client.get("/results").get_data(as_text=True)
    assert "Experimental skin type model" in results

    # an uncertain result never drives advice, even if "accept" were sent
    if skin["uncertain"]:
        routine = skincare.build_routine(analysis, {"skin_ai": "accept", "skin_type": "dry"})
        assert (routine["skin_type"], routine["skin_source"]) == ("dry", "self-reported")

    post("/skincare", {"skin_type": "oily", "acne_level": "mild"})
    assert "self-reported" in client.get("/skincare").get_data(as_text=True)
    post("/diet", {"age": "22", "diet_type": "vegetarian"})
    post("/exercise", {"age": "22", "minutes": "30", "activity_level": "moderate",
                       "experience": "beginner", "fitness_goal": "general"})
    post("/lifestyle", {"sleep_hours": "6"})
    post("/settings", {"language": "ta"})
    for url in ("/dashboard", "/skincare", "/diet", "/exercise", "/lifestyle", "/report"):
        assert client.get(url).status_code == 200
    assert "சருமத்தின் வகை" in client.get("/dashboard").get_data(as_text=True)

    post("/settings", {"language": "en"})            # the PDF text is checked in English; Tamil PDFs are tested elsewhere
    monkeypatch.setattr("reportlab.rl_config.pageCompression", 0)
    monkeypatch.setattr("reportlab.rl_config.useA85", 0)
    pdf = post("/report/download", {}).data
    assert pdf.startswith(b"%PDF") and b"Skin type model accuracy" in pdf
    assert b"Acne model accuracy" in pdf or not analysis["acne"]["available"]
