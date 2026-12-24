"""Dataset preparation and skin type integration.

Everything here uses random pictures and an untrained network: it tests code, never accuracy.
"""
from conftest import sign_in
import csv
import json
import shutil
import sys
import zipfile

import cv2
import numpy as np
import pytest

import config
from modules import model_performance, preprocessing, skincare
from modules.classifier_base import SkinModel
from modules.skin_classifier import CLASSES
from training import common, dataset_tools

sys.path.insert(0, str(config.BASE_DIR / "scripts"))
import inspect_skin_type_dataset as insp  # noqa: E402

OILY = {"available": True, "label": "oily", "confidence": 90.0, "uncertain": False,
        "needs_confirmation": True}


def _noise(path, seed, size=200):
    path.parent.mkdir(parents=True, exist_ok=True)
    image = np.random.default_rng(seed).integers(0, 255, (size, size, 3), dtype=np.uint8)
    cv2.imwrite(str(path), image)
    return image


@pytest.fixture
def download(tmp_path):
    root = tmp_path / "download"
    seed = 0
    for name in CLASSES:
        for i in range(12):
            seed += 1
            _noise(root / "train" / name / f"{i}.png", seed)
    first = cv2.imread(str(root / "train" / "dry" / "0.png"))
    cv2.imwrite(str(root / "train" / "dry" / "mirror.png"), cv2.flip(first, 1))
    shutil.copy(root / "train" / "oily" / "0.png", root / "train" / "oily" / "copy.png")
    whole = (root / "train" / "normal" / "0.png").read_bytes()
    (root / "train" / "normal" / "cut.png").write_bytes(whole[: len(whole) // 2])
    return root


def test_export_records_exclusions_and_a_leak_free_split(download, tmp_path):
    before = {p: p.read_bytes() for p in download.rglob("*") if p.is_file()}
    report = insp.inspect(download, face_check=False)
    archive = insp.export(report, tmp_path / "skin_type", tmp_path / "out")

    with open(tmp_path / "out" / "excluded_files.csv", encoding="utf-8", newline="") as handle:
        reasons = sorted(row["reason"] for row in csv.DictReader(handle))
    assert reasons == ["corrupted", "exact_duplicate", "mirrored_duplicate"]
    assert report["class_counts_cleaned"] == {"dry": 12, "normal": 12, "oily": 12}
    assert report["subject_identifiers"] is False

    # the counts promised in the zip are exactly what the notebook's split gives
    with zipfile.ZipFile(archive) as z:
        z.extractall(tmp_path / "unzipped")
    folder = tmp_path / "unzipped" / "skin_type"
    manifest = json.loads((folder / "dataset_manifest.json").read_text(encoding="utf-8"))
    samples, _ = dataset_tools.scan_dataset(folder, list(CLASSES))
    splits = dataset_tools.split_by_subject(samples, manifest["seed"])
    for name, part in zip(("train", "validation", "test"), splits):
        assert manifest["split_counts"][name] == {c: sum(s[1] == c for s in part) for c in CLASSES}
    assert sum(len(p) for p in splits) == 36
    assert not {s[0] for s in splits[0]} & {s[0] for s in splits[2]}

    for name in ("dataset_report.md", "dataset_stats.json", "samples_oily.jpg", "split.csv"):
        assert (tmp_path / "out" / name).exists(), name
    assert before == {p: p.read_bytes() for p in download.rglob("*") if p.is_file()}


def test_export_must_not_write_inside_the_download(download):
    report = insp.inspect(download, face_check=False)
    with pytest.raises(SystemExit):
        insp.export(report, download / "clean")


def test_exported_mobilenet_loads_and_predicts_like_in_training(tmp_path):
    keras = pytest.importorskip("tensorflow").keras
    keras.utils.set_random_seed(1)
    model, _ = common.build_model("mobilenet", len(CLASSES), None)     # untrained: code test only
    model.save(tmp_path / "model.keras")
    (tmp_path / "class_labels.json").write_text(json.dumps(list(CLASSES)), encoding="utf-8")
    (tmp_path / "metadata.json").write_text(json.dumps(
        {"classes": list(CLASSES), "image_size": common.IMAGE_SIZE, "temperature": 1.0,
         "preprocessing": preprocessing.CONFIG, "notes": common.model_notes({"task": "skin_type"})}),
        encoding="utf-8")

    face = np.random.default_rng(3).integers(0, 255, (300, 260, 3), dtype=np.uint8)
    result = SkinModel(tmp_path, "Skin type", CLASSES).predict(face)
    direct = model.predict(preprocessing.to_model_input(face)[np.newaxis].astype(np.float32), verbose=0)[0]
    assert result["available"] and list(result["probabilities"]) == list(CLASSES)
    assert result["label"] == CLASSES[int(direct.argmax())]
    assert result["uncertain"] == (direct.max() < config.CONFIDENCE_THRESHOLD)
    assert any("Experimental" in note for note in result["notes"])


@pytest.mark.parametrize("profile, expected", [
    ({}, ("unknown", "AI suggestion not yet confirmed")),
    ({"skin_type": "dry"}, ("dry", "self-reported")),
    ({"skin_ai": "accept"}, ("oily", "model prediction")),
    ({"skin_ai": "reject"}, ("unknown", "not available")),
    ({"skin_ai": "reject", "skin_type": "normal"}, ("normal", "self-reported")),
    ({"acne_ai": "accept"}, ("unknown", "AI suggestion not yet confirmed")),
])
def test_skin_type_advice_needs_confirmation(profile, expected):
    routine = skincare.build_routine({"skin_type": OILY}, profile)
    assert (routine["skin_type"], routine["skin_source"]) == expected


def test_skincare_page_offers_confirm_and_reject_for_skin_type(monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module, "current", lambda: {
        "analysis": {"skin_type": OILY, "acne": {"available": False}}, "profile": {}})
    app_module.app.config["TESTING"] = True
    page = sign_in(app_module.app.test_client()).get("/skincare").get_data(as_text=True)
    assert 'name="skin_ai"' in page and 'value="accept"' in page and 'value="reject"' in page


def test_skin_results_are_shown_only_for_the_installed_model(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(config, "SKIN_MODEL_DIR", tmp_path / "models")
    assert model_performance.skin_performance() is None             # nothing trained
    folder = tmp_path / "evaluation" / "skin_type"
    folder.mkdir(parents=True)
    (tmp_path / "models").mkdir()
    metrics = {"images": 10, "accuracy": 0.5, "macro_f1": 0.4, "accuracy_when_certain": None}
    (folder / "test_metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    (tmp_path / "models" / "model.keras").write_bytes(b"stand-in")
    (tmp_path / "models" / "metadata.json").write_text('{"test_accuracy": 0.9}', encoding="utf-8")
    assert model_performance.skin_performance() is None             # results of another run
    (tmp_path / "models" / "metadata.json").write_text('{"test_accuracy": 0.5}', encoding="utf-8")
    assert "50%" in model_performance.skin_performance()["summary"]


def test_calibration_report_measures_overconfidence(tmp_path):
    raw = np.tile([0.9, 0.05, 0.05], (10, 1))
    labels = np.array([0] * 6 + [1] * 4)                            # right 60 % of the time
    common.save_calibration(raw, raw, labels, tmp_path, "test", 1.0)
    result = json.loads((tmp_path / "test_calibration.json").read_text(encoding="utf-8"))
    assert result["before"]["expected_calibration_error"] == pytest.approx(0.3)
    assert (tmp_path / "test_reliability.png").exists()


def test_skin_type_notebook_resumes_from_drive_and_uses_the_exported_zip():
    nb = json.loads((config.BASE_DIR / "training" / "FaceSkin_Skin_Type_Training.ipynb").read_text(encoding="utf-8"))
    code = "".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    assert 'DRIVE / "skin_type.zip"' in code
    assert "resume_dir=RESUME_DIR" in code and 'RESUME_DIR = DRIVE /' in code
    assert "GPU" in code and "raise SystemExit" in code


def test_augmented_versions_of_one_photo_are_reduced_to_one(tmp_path):
    """Roboflow names tie altered copies together even when their pixels no longer match."""
    root = tmp_path / "download"
    _noise(root / "train" / "dry" / "dry_a1_jpg.rf.111.png", 1)
    _noise(root / "test" / "dry" / "dry_a1_jpg.rf.222.png", 2)        # same source, other pixels
    _noise(root / "train" / "oily" / "oily_b2_jpg.rf.333.png", 3)
    shutil.copy(root / "train" / "oily" / "oily_b2_jpg.rf.333.png",
                root / "train" / "oily" / "oily_b2_jpg.rf.333 - Copy.png")
    # one photo under two classes: every version of both sources goes
    (root / "train" / "normal").mkdir(parents=True)
    _noise(root / "train" / "normal" / "normal_c3_jpg.rf.444.png", 4)
    shutil.copy(root / "train" / "normal" / "normal_c3_jpg.rf.444.png",
                root / "train" / "dry" / "dry_d4_jpg.rf.555.png")
    _noise(root / "valid" / "dry" / "dry_d4_jpg.rf.666.png", 5)

    report = insp.inspect(root, face_check=False)
    assert report["class_counts_cleaned"] == {"dry": 1, "oily": 1}
    assert report["source_photos_in_several_uploader_splits"] == 2
    assert report["excluded_by_reason"]["augmented_copy"] == 1
    reasons = {e["file"].replace("\\", "/"): e["reason"] for e in report["_excluded"]}
    assert "conflict" in reasons["valid/dry/dry_d4_jpg.rf.666.png"]


def _scene(seed):
    """A picture with many corners, so that keypoints can be matched."""
    rng = np.random.default_rng(seed)
    image = np.full((400, 400, 3), 128, np.uint8)
    for _ in range(140):
        corner = rng.integers(0, 370, 2)
        cv2.rectangle(image, corner.tolist(), (corner + rng.integers(8, 40, 2)).tolist(),
                      rng.integers(50, 255, 3).tolist(), -1)
    return image


def test_keypoints_recognise_a_rotated_crop_but_not_another_picture():
    orb = cv2.ORB_create(1000)

    def points(image):
        return orb.detectAndCompute(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), None)
    original = _scene(1)
    turn = cv2.getRotationMatrix2D((200, 200), 8, 1.1)
    altered = cv2.warpAffine(original, turn, (400, 400))[20:380, 30:390]
    assert insp.keypoint_matches(points(original), points(altered)) >= insp.MIN_KEYPOINTS
    assert insp.keypoint_matches(points(original), points(_scene(2))) == 0


def test_black_padding_does_not_make_different_photos_look_alike():
    boxed = [cv2.copyMakeBorder(_scene(s)[:, :200], 0, 0, 100, 100, cv2.BORDER_CONSTANT) for s in (3, 4)]
    assert np.array_equal(insp.trim(boxed[0]), boxed[0][:, 100:300])
    hashes = [dataset_tools.difference_hash(insp.trim(b)) for b in boxed]
    assert insp.distances(np.array(hashes[:1], np.uint64), np.uint64(hashes[1]))[0] > 3
