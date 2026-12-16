"""Independent re-scoring of an exported acne model (classifier only).

Re-computes every test metric from the model file and the official ACNE04 test list,
using code that does NOT share the training pipeline (own image reading, own metrics),
then compares with what Colab reported (test_predictions.csv, test_metrics.json).

This checks the CLASSIFIER only. It does not test face detection, quality checks or the
clear-skin check, and matching numbers do not prove real-world accuracy.

Usage:  python scripts/rescore_acne_model.py [--model models/acne] [--out evaluation/acne/rescore]
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

LEVELS = {0: "mild", 1: "moderate", 2: "severe", 3: "very_severe"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_list(path: Path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            rows.append((parts[0], int(parts[1])))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(ROOT / "models" / "acne"))
    ap.add_argument("--evaluation", default=str(ROOT / "evaluation" / "acne"))
    ap.add_argument("--data", default=str(ROOT / "datasets" / "acne" / "Classification"))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    model_dir, evaluation, data = Path(args.model), Path(args.evaluation), Path(args.data)
    out = Path(args.out) if args.out else evaluation / "rescore"
    out.mkdir(parents=True, exist_ok=True)
    checks, problems = {}, []

    # 1. File integrity -----------------------------------------------------
    meta = json.loads((model_dir / "metadata.json").read_text(encoding="utf-8"))
    labels = json.loads((model_dir / "class_labels.json").read_text(encoding="utf-8"))
    saved_pre = json.loads((model_dir / "preprocessing.json").read_text(encoding="utf-8"))
    from modules import preprocessing
    checks["model_sha256"] = sha256(model_dir / "model.keras")
    checks["model_bytes"] = (model_dir / "model.keras").stat().st_size
    checks["labels_match_metadata"] = labels == meta["classes"]
    checks["saved_preprocessing_matches_app"] = saved_pre == preprocessing.CONFIG
    checks["class_order"] = labels
    checks["class_order_is_ascending_severity"] = labels == list(LEVELS.values())

    # 2. Dataset split --------------------------------------------------------
    split_rows = list(csv.DictReader(open(evaluation / "split.csv", encoding="utf-8")))
    for r in split_rows:
        r["name"] = r["path"].replace("\\", "/").split("/")[-1]
    by_split = {s: [r for r in split_rows if r["split"] == s] for s in ("train", "validation", "test")}
    names = {s: {r["name"] for r in rows} for s, rows in by_split.items()}
    official_test = {n: l for n, l in read_list(data / "NNEW_test_0.txt")}
    official_trainval = {n: l for n, l in read_list(data / "NNEW_trainval_0.txt")}
    checks["split_sizes"] = {s: len(v) for s, v in by_split.items()}
    checks["official_list_sizes"] = {"test": len(official_test), "trainval": len(official_trainval)}
    checks["overlap_train_test"] = len(names["train"] & names["test"])
    checks["overlap_val_test"] = len(names["validation"] & names["test"])
    checks["overlap_train_val"] = len(names["train"] & names["validation"])
    checks["test_not_in_official_test_list"] = sorted(names["test"] - set(official_test))
    checks["train_val_in_official_test_list"] = sorted((names["train"] | names["validation"]) & set(official_test))
    checks["official_test_images_dropped"] = sorted(set(official_test) - names["test"])
    # Class mapping: split.csv label must equal the official list level.
    wrong = [r["name"] for r in by_split["test"] if LEVELS[official_test[r["name"]]] != r["class"]]
    checks["test_label_vs_official_list_mismatches"] = wrong
    filename_clash = [r["name"] for r in by_split["test"]
                      if r["name"][5:6].isdigit() and int(r["name"][5]) != official_test[r["name"]]]
    checks["test_filename_level_vs_list_level_mismatches"] = filename_clash

    # 3. Predict through the app's own loader, own image reading ------------------
    from modules.acne_classifier import acne_model
    model, metadata = acne_model.load() if model_dir == ROOT / "models" / "acne" else (None, None)
    if model is None:
        from tensorflow import keras
        model = keras.models.load_model(model_dir / "model.keras", compile=False, safe_mode=True)
        metadata = meta
    size, temperature = metadata["image_size"], metadata.get("temperature", 1.0)
    classes = metadata["classes"]
    images, truth = [], []
    for r in by_split["test"]:
        img = cv2.imread(str(data / "JPEGImages" / r["name"]), cv2.IMREAD_COLOR)
        if img is None:
            problems.append(f"unreadable: {r['name']}")
            continue
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)                 # own preprocessing, spelled out
        images.append(cv2.resize(rgb, (size, size), interpolation=cv2.INTER_AREA).astype(np.float32))
        truth.append(classes.index(LEVELS[official_test[r["name"]]]))
    truth = np.array(truth)
    raw = model.predict(np.stack(images), verbose=0, batch_size=32)
    checks["raw_probabilities_sum_to_one_max_error"] = float(np.abs(raw.sum(axis=1) - 1).max())
    scaled = np.power(np.clip(raw, 1e-12, 1.0), 1.0 / temperature)
    prob = scaled / scaled.sum(axis=1, keepdims=True)
    pred = prob.argmax(axis=1)

    # 4. Metrics (sklearn, not the training helper) ---------------------------------
    from sklearn.metrics import (accuracy_score, confusion_matrix,
                                 precision_recall_fscore_support)
    p, r, f, s = precision_recall_fscore_support(truth, pred, labels=range(4), zero_division=0)
    mine = {"images": int(len(truth)), "accuracy": float(accuracy_score(truth, pred)),
            "macro_precision": float(p.mean()), "macro_recall": float(r.mean()),
            "macro_f1": float(f.mean()),
            "per_class_f1": dict(zip(classes, map(float, f))),
            "confusion_matrix": confusion_matrix(truth, pred, labels=range(4)).tolist(),
            "within_one_grade": float((abs(pred - truth) <= 1).mean())}

    # 5. Compare with Colab ------------------------------------------------------
    colab = json.loads((evaluation / "test_metrics.json").read_text(encoding="utf-8"))
    cp = list(csv.DictReader(open(evaluation / "test_predictions.csv", encoding="utf-8")))
    colab_pred = np.array([classes.index(x["predicted"]) for x in cp])
    colab_true = np.array([classes.index(x["true"]) for x in cp])
    colab_conf = np.array([float(x["confidence"]) for x in cp])
    cmp = {"colab_rows": len(cp), "my_rows": len(pred)}
    if len(cp) == len(pred):
        cmp["same_true_labels_in_same_order"] = bool((colab_true == truth).all())
        diff = np.where(colab_pred != pred)[0]
        cmp["prediction_disagreements"] = int(len(diff))
        cmp["disagreeing_rows"] = [{"index": int(i), "image": by_split["test"][i]["name"],
                                    "colab": classes[colab_pred[i]], "rescore": classes[pred[i]],
                                    "rescore_confidence": round(float(prob[i].max()), 3),
                                    "colab_confidence": float(colab_conf[i])} for i in diff]
        cmp["max_abs_confidence_difference"] = float(np.abs(prob.max(axis=1) - colab_conf).max())
        cmp["mean_abs_confidence_difference"] = float(np.abs(prob.max(axis=1) - colab_conf).mean())
    for key in ("accuracy", "macro_precision", "macro_recall", "macro_f1"):
        cmp[key] = {"colab": colab[key], "rescore": mine[key], "difference": mine[key] - colab[key]}
    cmp["confusion_matrix_identical"] = colab["confusion_matrix"] == mine["confusion_matrix"]

    result = {"scope": "classifier only, ACNE04 official fold-0 test images; NOT an application test",
              "integrity_and_split_checks": checks, "rescored_metrics": mine,
              "comparison_with_colab": cmp, "problems": problems}
    (out / "rescore_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    np.savetxt(out / "rescore_probabilities.csv", prob, delimiter=",", header=",".join(classes),
               comments="", fmt="%.5f")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
