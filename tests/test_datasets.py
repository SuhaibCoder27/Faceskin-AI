"""Dataset checks and evaluation maths.

The tiny random pictures only test the file handling code. They are never used
to train or judge a model.
"""
import json

import cv2
import numpy as np
import pytest

from training import common, dataset_tools

RNG = np.random.default_rng(3)


def picture(path, size=64):
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), RNG.integers(0, 255, (size, size, 3), np.uint8))
    return path


def test_damaged_files_and_conflicting_labels_are_removed(tmp_path):
    for label in ("dry", "oily"):
        for i in range(3):
            picture(tmp_path / label / f"{i}.png")
    (tmp_path / "oily" / "broken.jpg").write_bytes(b"junk")
    (tmp_path / "oily" / "same.png").write_bytes((tmp_path / "dry" / "0.png").read_bytes())
    picture(tmp_path / "eczema" / "1.png")
    samples, report = dataset_tools.scan_dataset(tmp_path, ["dry", "oily"])
    names = {(p.parent.name, p.name) for p, _, _ in samples}
    assert ("dry", "0.png") not in names and len(samples) == 5
    assert len(report["damaged"]) == 1 and len(report["conflicts"]) == 1
    assert report["ignored_folders"] == ["eczema"]


def test_resized_copy_stays_in_the_same_split_group(tmp_path):
    original = np.tile(np.linspace(0, 255, 64, dtype=np.uint8), (64, 1))
    original[20:40, 10:30] = 0
    (tmp_path / "dry").mkdir()
    cv2.imwrite(str(tmp_path / "dry" / "a.png"), original)
    cv2.imwrite(str(tmp_path / "dry" / "b.png"), cv2.resize(original, (128, 128)))
    picture(tmp_path / "dry" / "c.png")
    samples, report = dataset_tools.scan_dataset(tmp_path, ["dry"])
    groups = {p.name: g for p, _, g in samples}
    assert groups["a.png"] == groups["b.png"] != groups["c.png"]
    assert report["near_duplicate_groups"] == 1


def test_statistics_flag_imbalance_and_missing_classes():
    samples = [("x", "dry", i) for i in range(10)] + [("x", "oily", 99)]
    stats = dataset_tools.statistics(samples, ["dry", "normal", "oily"])
    assert stats["imbalanced"] and stats["imbalance_ratio"] == 10
    assert stats["missing_classes"] == ["normal"]


def test_official_acne04_lists_are_used(tmp_path):
    names = [f"levle{level}_{i}.jpg" for level in range(4) for i in range(6)]
    for name in names:
        picture(tmp_path / "JPEGImages" / name)
    line = lambda n: f"{n}  {n[5]}  3\n"
    test_names = [n for n in names if n.endswith("_0.jpg")]
    (tmp_path / "NNEW_trainval_0.txt").write_text(
        "".join(line(n) for n in names if n not in test_names), encoding="utf-8")
    (tmp_path / "NNEW_test_0.txt").write_text("".join(map(line, test_names)), encoding="utf-8")
    levels = common.acne_mapping()["acne04_levels"]
    trainval, test, report = dataset_tools.scan_acne04(tmp_path, levels)
    assert {p.name for p, _, _ in test} == set(test_names)
    assert not {p.name for p, _, _ in trainval} & set(test_names)
    assert {c for _, c, _ in test} == {"mild", "moderate", "severe", "very_severe"}
    assert not report["name_label_mismatch"] and not report["missing_files"]


def test_missing_acne04_lists_are_reported(tmp_path):
    with pytest.raises(FileNotFoundError):
        dataset_tools.scan_acne04(tmp_path, {"0": "mild"})


def test_too_little_data_creates_no_model(tmp_path):
    for label in common.SKIN_CLASSES:
        picture(tmp_path / "data" / label / "1.png")
    with pytest.raises(SystemExit, match="No model was created"):
        common.prepare_data("skin_type", tmp_path / "data", tmp_path / "eval")


def test_metrics_on_a_known_example():
    probabilities = np.array([[0.9, 0.1], [0.8, 0.2], [0.55, 0.45], [0.2, 0.8]])
    result = common.compute_metrics(probabilities, np.array([0, 0, 1, 1]), ["a", "b"], 0.6)
    assert result["accuracy"] == 0.75
    assert result["confusion_matrix"] == [[2, 0], [1, 1]]
    assert result["macro_f1"] == pytest.approx((0.8 + 2 / 3) / 2)
    assert result["accuracy_when_certain"] == 1.0 and result["share_shown_as_certain"] == 0.75


def test_colab_bundle_holds_code_only(tmp_path):
    import zipfile
    from scripts.make_colab_bundle import main
    names = zipfile.ZipFile(main(tmp_path / "bundle.zip")).namelist()
    assert "training/common.py" in names and "modules/preprocessing.py" in names
    assert not any(n.startswith(("datasets/", "instance/", "tests/")) or n == ".env" for n in names)


@pytest.mark.parametrize("name", ["FaceSkin_Skin_Type_Training.ipynb",
                                  "FaceSkin_Acne_Severity_Training.ipynb"])
def test_notebook_code_is_valid_python(name):
    import config
    cells = json.loads((config.BASE_DIR / "training" / name).read_text(encoding="utf-8"))["cells"]
    for cell in cells:
        if cell["cell_type"] == "code":
            compile("".join(cell["source"]), name, "exec")
