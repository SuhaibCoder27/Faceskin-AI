"""Acne Model V1 must stay frozen and identifiable."""
import hashlib
import json

import config

ARCHIVE = config.MODELS_DIR / "archive" / "acne_v1"


def test_v1_archive_matches_manifest():
    manifest = json.loads((ARCHIVE / "MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["version"] == "acne-v1"
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((ARCHIVE / name).read_bytes()).hexdigest() == digest, name


def test_v1_archive_has_everything_needed_to_restore():
    for name in ("model.keras", "class_labels.json", "preprocessing.json", "metadata.json",
                 "evaluation/test_metrics.json", "evaluation/history.json", "evaluation/split.csv"):
        assert (ARCHIVE / name).exists(), name


def test_live_model_records_its_version():
    meta = json.loads((config.ACNE_MODEL_DIR / "metadata.json").read_text(encoding="utf-8"))
    assert meta["model_version"] in {"acne-v1", "acne-v2"}


def test_performance_summary_names_the_version():
    from modules.model_performance import acne_performance
    assert "Acne Model V" in acne_performance()["summary"]


def test_rescore_script_exists_and_is_classifier_only():
    text = (config.BASE_DIR / "scripts" / "rescore_acne_model.py").read_text(encoding="utf-8")
    assert "NOT an application test" in text
