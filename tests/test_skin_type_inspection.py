"""The skin type inspection script, run on a tiny synthetic dataset (tests code, not the real data)."""
import sys

import cv2
import numpy as np

import config

sys.path.insert(0, str(config.BASE_DIR / "scripts"))
import inspect_skin_type_dataset as insp  # noqa: E402


def _img(path, seed, size=200):
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    cv2.imwrite(str(path), rng.integers(0, 255, (size, size, 3), dtype=np.uint8))


def test_inspection_finds_duplicates_conflicts_damage_and_leakage(tmp_path):
    _img(tmp_path / "Train" / "oily" / "a.jpg", 1)
    _img(tmp_path / "Test" / "oily" / "a_copy.jpg", 1)                  # exact copy across uploader splits
    (tmp_path / "Test" / "oily" / "a_copy.jpg").write_bytes((tmp_path / "Train" / "oily" / "a.jpg").read_bytes())
    _img(tmp_path / "Train" / "dry" / "b.jpg", 2)
    (tmp_path / "Train" / "normal").mkdir(parents=True)
    (tmp_path / "Train" / "normal" / "b_conflict.jpg").write_bytes((tmp_path / "Train" / "dry" / "b.jpg").read_bytes())
    _img(tmp_path / "Train" / "normal" / "c.jpg", 3)
    (tmp_path / "Train" / "normal" / "broken.jpg").write_bytes(b"not an image")
    _img(tmp_path / "Train" / "dry" / "tiny.jpg", 4, size=40)
    _img(tmp_path / "Misc" / "stray.jpg", 5)

    report = insp.inspect(tmp_path, face_check=False)
    assert report["damaged"] == [str(__import__("pathlib").Path("Train/normal/broken.jpg"))]
    assert report["exact_duplicate_extra_files"] == 1
    assert report["label_conflict_groups_exact"] == 1
    assert report["exact_duplicates_across_uploader_splits"] == 1
    assert len(report["small"]) == 1 and len(report["unlabelled"]) == 1
    # the conflicting picture is removed from every class; the duplicate is kept once
    assert report["class_counts_after_removing_exact_duplicates_and_conflicts"] == {"oily": 1, "normal": 1, "dry": 1}


def test_export_writes_class_folders_and_refuses_to_overwrite(tmp_path):
    _img(tmp_path / "d" / "dry" / "x.jpg", 7)
    _img(tmp_path / "d" / "oily" / "y.jpg", 8)
    report = insp.inspect(tmp_path / "d", face_check=False)
    archive = insp.export(report, tmp_path / "clean")
    assert (tmp_path / "clean" / "dry").is_dir() and archive.endswith(".zip")
    try:
        insp.export(report, tmp_path / "clean")
        raise AssertionError("should refuse")
    except SystemExit:
        pass
