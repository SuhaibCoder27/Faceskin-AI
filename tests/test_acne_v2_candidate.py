"""Acne V2 candidate: files, compatibility with the app, and the rule that it never drives advice.

The candidate is EXPERIMENTAL (validation numbers only). These tests check that the files are the
ones that were verified, that the app can load and run them, that V1 is still the default, and that
the developer switch only adds a clearly labelled side result.
"""
import hashlib
import io
import json
import re

import numpy as np
import pytest

import config
from conftest import png_bytes, sign_in
from modules import classifier_base, pipeline, preprocessing, skincare
from modules.acne_classifier import acne_model, acne_v2_model, experimental_v2

V2 = config.ACNE_V2_DIR
V1_ARCHIVE = config.MODELS_DIR / "archive" / "acne_v1"
CLASSES = ["mild", "moderate", "severe", "very_severe"]

pytestmark = pytest.mark.skipif(not acne_v2_model.is_available(), reason="V2 candidate files not present")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


# ------------------------------------------------------------ files and metadata
def test_candidate_files_match_the_verified_hashes():
    manifest = load_json(V2 / "MANIFEST.json")
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((V2 / name).read_bytes()).hexdigest() == digest, name


def test_candidate_is_labelled_experimental_and_honest_about_its_evidence():
    meta = load_json(V2 / "metadata.json")
    assert meta["model_version"] == "acne-v2-candidate"
    assert "experimental" in meta["model_name"].lower()
    assert "Never evaluated on an independent test set." in meta["notes"]
    assert "test_accuracy" not in meta                      # no test number exists, so none may be claimed
    assert "validation_metrics" in meta and meta["experiment"] == "E6_ordinal_severity"


def test_candidate_class_order_and_preprocessing_match_the_app():
    meta = load_json(V2 / "metadata.json")
    assert load_json(V2 / "class_labels.json") == meta["classes"] == CLASSES
    assert load_json(V2 / "preprocessing.json") == preprocessing.CONFIG == meta["preprocessing"]
    assert meta["face_crop"] is False and meta["confidence_threshold"] == 0.6
    assert 0.05 <= meta["temperature"] <= 20


def test_recorded_validation_numbers_are_the_ones_that_were_reproduced():
    m = load_json(V2 / "metadata.json")["validation_metrics"]
    assert round(m["accuracy"], 4) == 0.6810 and round(m["quadratic_kappa"], 3) == 0.802
    assert m["severe_recall"] == 0.6


# ------------------------------------------------------------ the model itself
def test_candidate_loads_through_the_apps_own_loader_with_safe_mode():
    model, metadata = acne_v2_model.load()
    assert tuple(model.input_shape[1:]) == (224, 224, 3)
    assert model.output_shape[-1] == 4 == len(metadata["classes"])


def test_outputs_are_four_ordered_probabilities_that_sum_to_one():
    model, _ = acne_v2_model.load()
    x = np.random.default_rng(0).uniform(0, 255, (6, 224, 224, 3)).astype("float32")
    p = model.predict(x, verbose=0)
    assert p.shape == (6, 4) and np.allclose(p.sum(axis=1), 1, atol=1e-4) and (p >= 0).all()
    # ordinal head: P(grade > k) can never rise as k rises
    above = np.stack([p[:, k + 1:].sum(axis=1) for k in range(3)], axis=1)
    assert (above[:, 0] >= above[:, 1] - 1e-5).all() and (above[:, 1] >= above[:, 2] - 1e-5).all()


def test_prediction_is_repeatable_and_returns_the_apps_result_shape(photo):
    first, second = acne_v2_model.predict(photo), acne_v2_model.predict(photo)
    assert first["available"] and first["probabilities"] == second["probabilities"]
    assert first["label"] in CLASSES and set(first["probabilities"]) == set(CLASSES)
    assert abs(sum(first["probabilities"].values()) - 100) < 0.5


def test_unusable_images_never_crash():
    for bad in (None, np.zeros((0, 0, 3), np.uint8)):
        result = acne_v2_model.predict(bad)
        assert result["available"] is False and "message" in result


def test_a_candidate_with_changed_class_order_is_refused(tmp_path):
    for f in ("metadata.json", "class_labels.json", "preprocessing.json"):
        (tmp_path / f).write_text((V2 / f).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "model.keras").write_bytes((V2 / "model.keras").read_bytes())
    (tmp_path / "class_labels.json").write_text(json.dumps(list(reversed(CLASSES))), encoding="utf-8")
    broken = classifier_base.SkinModel(tmp_path, "V2 copy", tuple(CLASSES))
    with pytest.raises(classifier_base.ModelError):
        broken.load()
    assert broken.predict(np.zeros((50, 50, 3), np.uint8))["available"] is False


# ------------------------------------------------------------ V1 stays the default
def test_v1_is_still_the_live_default_and_untouched():
    live = load_json(config.ACNE_MODEL_DIR / "metadata.json")
    assert live["model_version"] == "acne-v1" and live["test_accuracy"] == pytest.approx(0.5704, abs=1e-4)
    live_hash = hashlib.sha256((config.ACNE_MODEL_DIR / "model.keras").read_bytes()).hexdigest()
    archive_hash = hashlib.sha256((V1_ARCHIVE / "model.keras").read_bytes()).hexdigest()
    assert live_hash == archive_hash
    assert acne_model.folder == config.ACNE_MODEL_DIR != acne_v2_model.folder


def test_the_switch_is_off_by_default_and_changes_nothing_when_off():
    assert config.EXPERIMENTAL_ACNE_V2 is False
    assert experimental_v2(np.zeros((50, 50, 3), np.uint8), {"available": False}, {"evidence": True}) is None


# ------------------------------------------------------------ experimental mode
def spots_found(monkeypatch):
    monkeypatch.setattr("modules.clear_skin_check.spot_evidence",
                        lambda *a: {"spots": 9, "needed": 3, "evidence": True})


def test_experimental_result_is_separate_labelled_and_never_used_for_advice(photo, small_face_allowed, monkeypatch):
    spots_found(monkeypatch)
    off = pipeline.analyse(png_bytes(photo), "a.png")
    assert off["acne_v2_experimental"] is None
    monkeypatch.setattr(config, "EXPERIMENTAL_ACNE_V2", True)
    on = pipeline.analyse(png_bytes(photo), "a.png")
    v2 = on["acne_v2_experimental"]
    assert v2["experimental"] is True and v2["used_for_advice"] is False and v2["available"]
    # V1's result and everything computed from it are identical with the switch on or off
    assert on["acne"] == off["acne"] and on["acne"]["needs_confirmation"] is True
    assert on["acne"] != v2
    for profile in ({}, {"acne_ai": "accept"}, {"acne_level": "moderate"}):
        assert skincare.build_routine(on, profile) == skincare.build_routine(off, profile)


def test_experimental_result_is_gated_by_the_same_clear_skin_check(photo, small_face_allowed, monkeypatch):
    monkeypatch.setattr(config, "EXPERIMENTAL_ACNE_V2", True)
    monkeypatch.setattr("modules.clear_skin_check.spot_evidence",
                        lambda *a: {"spots": 0, "needed": 3, "evidence": False})
    result = pipeline.analyse(png_bytes(photo), "a.png")
    assert result["acne_v2_experimental"]["available"] is False and result["acne"]["available"] is False


def test_results_page_shows_the_experimental_panel_only_when_switched_on(photo, small_face_allowed, monkeypatch):
    from app import app
    app.config["TESTING"] = True
    spots_found(monkeypatch)

    def run(flag):
        monkeypatch.setattr(config, "EXPERIMENTAL_ACNE_V2", flag)
        client = sign_in(app.test_client())
        page = client.get("/upload").get_data(as_text=True)
        csrf = re.search(r'name="csrf-token" content="(\w+)"', page).group(1)
        client.post("/analyse", data={"consent": "yes", "csrf_token": csrf,
                                      "image": (io.BytesIO(png_bytes(photo)), "a.png")})
        return client.get("/results").get_data(as_text=True)

    assert 'data-experimental="acne-v2"' not in run(False)
    html = run(True)
    assert 'data-experimental="acne-v2"' in html
    panel = html.split('data-experimental="acne-v2"')[1].split("</details>")[0]
    assert "Experimental" in panel and "not</strong> used for your plan" in panel
    assert "%" not in re.sub(r"<[^>]+>", "", panel.split("not</strong>")[0])   # no accuracy or confidence figure shown


def test_candidate_metadata_no_longer_claims_class_weights_it_never_used():
    meta = load_json(V2 / "metadata.json")
    assert meta["settings"]["ordinal"] is True and meta["settings"]["class_weight"] is False
    fix = meta["metadata_corrections"][0]
    assert fix["field"] == "settings.class_weight" and fix["exported_value"] is True and fix["corrected_value"] is False
    assert load_json(V2 / "MANIFEST.json")["metadata_original_sha256"].startswith("5094b8dc")
