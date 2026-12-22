"""Local technical check of the Acne V2 candidate (validation split only, no training).

What it does
  1. Checks the four candidate files (hashes, class order, preprocessing, temperature).
  2. Loads the model the way the app does and inspects inputs, outputs and the ordinal head.
  3. Re-scores the 163 VALIDATION photos (V2 and V1 side by side) with its own image reading.
  4. Checks invalid input handling, repeat-prediction stability and speed.

The ACNE04 TEST photos are never opened here: the test set was already used for V1 and must
not be used to approve V2. Matching validation numbers prove the file works the same on this PC;
they do not show real-world accuracy.

Usage:  python scripts/verify_acne_v2.py [--candidate models/experimental/acne_v2_candidate]
"""
import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

LEVELS = {0: "mild", 1: "moderate", 2: "severe", 3: "very_severe"}


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def metrics(truth, pred) -> dict:
    from sklearn.metrics import (accuracy_score, cohen_kappa_score, confusion_matrix, f1_score,
                                 recall_score)
    recalls = recall_score(truth, pred, labels=range(4), average=None, zero_division=0)
    return {"images": int(len(truth)),
            "accuracy": float(accuracy_score(truth, pred)),
            "macro_f1": float(f1_score(truth, pred, average="macro", labels=range(4), zero_division=0)),
            "quadratic_kappa": float(cohen_kappa_score(truth, pred, weights="quadratic")),
            "within_one_grade": float((abs(pred - truth) <= 1).mean()),
            "severe_recall": float(recalls[2]),
            "per_class_recall": dict(zip(LEVELS.values(), map(float, recalls))),
            "confusion_matrix": confusion_matrix(truth, pred, labels=range(4)).tolist()}


def nll(prob, truth) -> float:
    return float(-np.log(np.clip(prob[np.arange(len(truth)), truth], 1e-12, 1)).mean())


def temper(raw, t):
    scaled = np.power(np.clip(raw, 1e-12, 1.0), 1.0 / t)
    return scaled / scaled.sum(axis=1, keepdims=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default=str(ROOT / "models" / "experimental" / "acne_v2_candidate"))
    ap.add_argument("--v1", default=str(ROOT / "models" / "archive" / "acne_v1"))
    ap.add_argument("--data", default=str(ROOT / "datasets" / "acne" / "Classification"))
    ap.add_argument("--split", default=str(ROOT / "evaluation" / "acne" / "split.csv"))
    ap.add_argument("--out", default=str(ROOT / "evaluation" / "acne_v2"))
    args = ap.parse_args()
    cand, v1dir, data, out = Path(args.candidate), Path(args.v1), Path(args.data), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report, problems = {}, []

    # 1. Files ---------------------------------------------------------------
    meta = json.loads((cand / "metadata.json").read_text(encoding="utf-8"))
    labels = json.loads((cand / "class_labels.json").read_text(encoding="utf-8"))
    saved_pre = json.loads((cand / "preprocessing.json").read_text(encoding="utf-8"))
    from modules import preprocessing
    report["files"] = {f.name: {"bytes": f.stat().st_size, "sha256": sha256(f)}
                       for f in sorted(cand.iterdir()) if f.is_file()}
    report["checks"] = {
        "labels_match_metadata": labels == meta["classes"],
        "class_order_is_ascending_severity": labels == list(LEVELS.values()),
        "preprocessing_json_matches_app": saved_pre == preprocessing.CONFIG,
        "metadata_preprocessing_matches_app": meta.get("preprocessing") == preprocessing.CONFIG,
        "temperature": meta["temperature"], "confidence_threshold": meta["confidence_threshold"],
        "face_crop_used_in_training": meta.get("face_crop"),
        "has_notes_field_the_app_reads": "notes" in meta,
    }

    # 2. Model structure -------------------------------------------------------
    import keras
    import tensorflow as tf
    report["versions"] = {"tensorflow": tf.__version__, "keras": keras.__version__}
    model = keras.models.load_model(cand / "model.keras", compile=False, safe_mode=True)
    ordinal = [l.name for l in model.layers if l.name in ("class_probabilities",)]
    report["model"] = {"input_shape": list(model.input_shape), "output_shape": list(model.output_shape),
                       "parameters": int(model.count_params()), "layers": len(model.layers),
                       "last_layers": [f"{l.name}:{type(l).__name__}" for l in model.layers[-4:]],
                       "has_fixed_ordinal_conversion_layer": bool(ordinal),
                       "has_random_augmentation_layers_inside": any("random" in l.name for l in model.layers)}
    report["checks"]["input_is_224x224x3"] = tuple(model.input_shape[1:]) == (224, 224, 3)
    report["checks"]["four_outputs"] = model.output_shape[-1] == 4

    # 3. Validation photos (names only from split.csv; test rows are skipped) ----------
    rows = [r for r in csv.DictReader(open(args.split, encoding="utf-8")) if r["split"] == "validation"]
    official = {}
    for f in ("NNEW_trainval_0.txt",):
        for line in (data / f).read_text(encoding="utf-8").splitlines():
            p = line.split()
            if len(p) >= 2:
                official[p[0]] = int(p[1])
    images, truth, names = [], [], []
    for r in rows:
        name = r["path"].replace("\\", "/").split("/")[-1]
        img = cv2.imread(str(data / "JPEGImages" / name), cv2.IMREAD_COLOR)
        if img is None:
            problems.append(f"unreadable: {name}")
            continue
        if LEVELS[official[name]] != r["class"]:
            problems.append(f"label disagrees with official list: {name}")
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        images.append(cv2.resize(rgb, (224, 224), interpolation=cv2.INTER_AREA).astype(np.float32))
        truth.append(list(LEVELS.values()).index(r["class"]))
        names.append(name)
    x, truth = np.stack(images), np.array(truth)
    report["validation_photos"] = {"count": int(len(truth)),
                                   "per_class": {LEVELS[i]: int((truth == i).sum()) for i in range(4)}}

    raw2 = model.predict(x, verbose=0, batch_size=32)
    p2 = temper(raw2, meta["temperature"])
    report["checks"]["raw_probabilities_sum_to_one_max_error"] = float(np.abs(raw2.sum(1) - 1).max())
    report["checks"]["raw_probabilities_min"] = float(raw2.min())
    # Ordinal sanity: P(grade>k) implied by the output must fall as k rises.
    above = np.stack([raw2[:, k + 1:].sum(1) for k in range(3)], axis=1)
    report["checks"]["ordinal_cumulative_non_increasing"] = bool((above[:, 0] >= above[:, 1] - 1e-5).all()
                                                                  and (above[:, 1] >= above[:, 2] - 1e-5).all())

    v1meta = json.loads((v1dir / "metadata.json").read_text(encoding="utf-8"))
    v1 = keras.models.load_model(v1dir / "model.keras", compile=False, safe_mode=True)
    raw1 = v1.predict(x, verbose=0, batch_size=32)
    p1 = temper(raw1, v1meta["temperature"])

    pred2, pred1 = p2.argmax(1), p1.argmax(1)
    report["v2_validation"] = metrics(truth, pred2)
    report["v1_validation"] = metrics(truth, pred1)
    report["calibration"] = {
        "v2_nll_raw": nll(raw2, truth), "v2_nll_at_stored_temperature": nll(p2, truth),
        "v2_best_temperature_on_validation": min(
            ((t, nll(temper(raw2, t), truth)) for t in np.round(np.arange(0.5, 2.01, 0.05), 2)),
            key=lambda item: item[1])[0],
        "v2_share_below_threshold_uncertain": float((p2.max(1) < meta["confidence_threshold"]).mean()),
        "v1_share_below_threshold_uncertain": float((p1.max(1) < v1meta["confidence_threshold"]).mean()),
        "v2_mean_confidence": float(p2.max(1).mean()), "v1_mean_confidence": float(p1.max(1).mean()),
        "v2_accuracy_when_confident": float((pred2 == truth)[p2.max(1) >= meta["confidence_threshold"]].mean()),
        "note": "argmax is unchanged by temperature scaling, so accuracy is the same raw or calibrated"}
    sev = truth == 2
    report["severe_analysis"] = {
        "severe_photos": int(sev.sum()),
        "v2_severe_predicted_as": {LEVELS[i]: int((pred2[sev] == i).sum()) for i in range(4)},
        "v1_severe_predicted_as": {LEVELS[i]: int((pred1[sev] == i).sum()) for i in range(4)},
        "v2_severe_or_very_severe_recall": float((pred2[truth >= 2] >= 2).mean()),
        "v1_severe_or_very_severe_recall": float((pred1[truth >= 2] >= 2).mean()),
        "v2_very_severe_recall": float((pred2[truth == 3] == 3).mean()),
        "v1_very_severe_recall": float((pred1[truth == 3] == 3).mean())}

    # Compare with the numbers recorded in metadata.json (Colab export)
    claimed = meta["validation_metrics"]
    report["colab_vs_local"] = {k: {"colab": claimed[k], "local": report["v2_validation"][k],
                                    "difference": report["v2_validation"][k] - claimed[k]}
                                for k in claimed}
    report["colab_vs_local"]["predictions_changed_by_batching"] = int(
        (model.predict(x[:8], verbose=0, batch_size=1).argmax(1) != raw2[:8].argmax(1)).sum())

    # 4. App-style use: invalid input, stability, speed -------------------------------
    from modules.classifier_base import SkinModel
    app_like = SkinModel(cand, "Acne V2 (experimental)", tuple(LEVELS.values()))
    bad = {"none": None, "empty_array": np.zeros((0, 0, 3), np.uint8), "tiny_1x1": np.zeros((1, 1, 3), np.uint8),
           "grayscale_2d": np.zeros((100, 100), np.uint8), "black": np.zeros((300, 300, 3), np.uint8),
           "white": np.full((300, 300, 3), 255, np.uint8),
           "random_noise": np.random.default_rng(0).integers(0, 255, (300, 300, 3), dtype=np.uint8)}
    handled = {}
    for label, image in bad.items():
        try:
            result = app_like.predict(image)
            handled[label] = {"available": result["available"],
                              "label": result.get("label"), "confidence": result.get("confidence"),
                              "uncertain": result.get("uncertain"), "message": result.get("message")}
        except Exception as error:     # the app must never crash on these
            handled[label] = {"crashed": f"{type(error).__name__}: {error}"}
    report["invalid_input"] = handled

    sample = cv2.cvtColor(x[0].astype(np.uint8), cv2.COLOR_RGB2BGR)
    first = app_like.predict(sample)
    repeats = [app_like.predict(sample) for _ in range(5)]
    report["stability"] = {"identical_over_6_runs": all(r["probabilities"] == first["probabilities"] for r in repeats),
                           "app_path_label": first["label"], "app_path_confidence": first["confidence"],
                           "app_path_matches_batch_prediction": first["label"] == LEVELS[int(pred2[0])]}
    flipped = model.predict(x[:, :, ::-1, :], verbose=0, batch_size=32)
    report["stability"]["label_unchanged_after_mirroring_photo"] = float((flipped.argmax(1) == raw2.argmax(1)).mean())
    report["stability"]["within_one_grade_after_mirroring"] = float((abs(flipped.argmax(1) - raw2.argmax(1)) <= 1).mean())

    def timing(m, count=30):
        one = x[:1]
        m.predict(one, verbose=0)                                  # warm up
        times = []
        for _ in range(count):
            start = time.perf_counter()
            m.predict(one, verbose=0)
            times.append((time.perf_counter() - start) * 1000)
        return {"median_ms": round(float(np.median(times)), 1), "p95_ms": round(float(np.percentile(times, 95)), 1)}
    start = time.perf_counter()
    model.predict(x, verbose=0, batch_size=32)
    report["speed"] = {"device": [d.name for d in tf.config.list_physical_devices()],
                       "v2_single_image": timing(model), "v1_single_image": timing(v1),
                       "v2_batch_163_seconds": round(time.perf_counter() - start, 2),
                       "v2_load_seconds": None}
    start = time.perf_counter()
    keras.models.load_model(cand / "model.keras", compile=False, safe_mode=True)
    report["speed"]["v2_load_seconds"] = round(time.perf_counter() - start, 2)

    report["problems"] = problems
    report["scope"] = ("Validation split only (163 ACNE04 photos). The 284 test photos were not opened. "
                       "Not an independent evaluation and not an application test.")
    (out / "local_validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    np.savetxt(out / "v2_validation_probabilities.csv", p2, delimiter=",", header=",".join(LEVELS.values()),
               comments="", fmt="%.5f")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
