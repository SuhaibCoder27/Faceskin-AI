"""Independent re-scoring of the exported skin type model.

Predicts every photo of the Colab split with the app's own model loader and computes the metrics
here (not with the training helpers), then compares with what Colab reported. It also scores the
train and validation photos without augmentation, to judge over- or under-fitting.

This checks the CLASSIFIER on the dataset photos. It does not show real-world accuracy.

    python scripts/rescore_skin_model.py --data C:/Users/<you>/skin_type
"""
import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path, PurePosixPath

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules import preprocessing  # noqa: E402
from modules.skin_classifier import skin_type_model  # noqa: E402
from training.dataset_tools import read_image  # noqa: E402

SPLITS = ("train", "validation", "test")


def wilson_interval(right: int, total: int, z: float = 1.96):
    """95 % confidence range of a share measured on a limited number of photos."""
    p = right / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return [centre - half, centre + half]


def metrics(truth: np.ndarray, predicted: np.ndarray, classes: list) -> dict:
    n = len(classes)
    matrix = np.zeros((n, n), int)
    np.add.at(matrix, (truth, predicted), 1)
    right = np.diag(matrix).astype(float)
    precision = right / np.maximum(matrix.sum(axis=0), 1)
    recall = right / np.maximum(matrix.sum(axis=1), 1)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    return {
        "images": int(len(truth)),
        "correct": int(right.sum()),
        "accuracy": float(right.sum() / len(truth)),
        "accuracy_95_percent_range": wilson_interval(int(right.sum()), len(truth)),
        "majority_class_baseline": float(matrix.sum(axis=1).max() / len(truth)),
        "macro_precision": float(precision.mean()),
        "macro_recall": float(recall.mean()),
        "macro_f1": float(f1.mean()),
        "per_class": {c: {"precision": float(precision[i]), "recall": float(recall[i]),
                          "f1-score": float(f1[i]), "support": int(matrix[i].sum())}
                      for i, c in enumerate(classes)},
        "confusion_matrix": matrix.tolist(),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True, help="the exported folder with dry/normal/oily")
    ap.add_argument("--evaluation", type=Path, default=ROOT / "evaluation" / "skin_type")
    args = ap.parse_args()
    evaluation, out = args.evaluation, args.evaluation / "rescore"
    out.mkdir(parents=True, exist_ok=True)

    model, meta = skin_type_model.load()
    classes = meta["classes"]
    with open(evaluation / "split.csv", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:       # Colab paths: only the class folder and file name matter here
        path = PurePosixPath(row["path"])
        row["name"] = f"{path.parent.name}/{path.name}"

    result = {"scope": "classifier on the dataset's photos; NOT a real-world test",
              "model_sha256": hashlib.sha256(skin_type_model.model_path.read_bytes()).hexdigest()}
    local = evaluation / "dataset" / "split.csv"
    if local.exists():
        with open(local, encoding="utf-8", newline="") as handle:
            mine = {(r["split"], Path(r["path"]).parent.name + "/" + Path(r["path"]).name)
                    for r in csv.DictReader(handle)}
        result["split_identical_to_local_split"] = mine == {(r["split"], r["name"]) for r in rows}

    test_predictions, test_cropped = [], []
    for split in SPLITS:
        part = [r for r in rows if r["split"] == split]
        truth, inputs, predicted, probabilities, cropped = [], [], [], [], 0
        for row in part:
            image = read_image(args.data / row["name"])
            face = preprocessing.face_for_model(image)
            found = face is not None
            cropped += found
            face = image if face is None else face          # as in training
            truth.append(classes.index(row["class"]))
            inputs.append(preprocessing.to_model_input(face, meta["image_size"]))
            if split == "test":                              # one by one, exactly as the app does it
                answer = skin_type_model.predict(face)
                predicted.append(classes.index(answer["label"]))
                probabilities.append([answer["probabilities"][c] / 100 for c in classes])
                test_predictions.append((row, answer))
                test_cropped.append(found)
        truth = np.array(truth)
        raw = model.predict(np.stack(inputs).astype(np.float32), batch_size=32, verbose=0)
        if split != "test":
            predicted = raw.argmax(axis=1)
        result[split] = metrics(truth, np.array(predicted), classes)
        result[split]["faces_cropped"] = cropped
        result[split]["log_loss_before_calibration"] = float(
            -np.log(np.clip(raw[np.arange(len(truth)), truth], 1e-12, 1)).mean())
        if split == "test":
            result[split]["highest_calibrated_confidence"] = float(np.max(probabilities))
            result[split]["shown_as_certain_by_the_app"] = int(
                sum(not a["uncertain"] for _, a in test_predictions))

    colab = json.loads((evaluation / "test_metrics.json").read_text(encoding="utf-8"))
    with open(evaluation / "test_predictions.csv", encoding="utf-8", newline="") as handle:
        theirs = list(csv.DictReader(handle))
    differences = [{"index": i, "file": row["name"], "colab": c["predicted"], "here": a["label"],
                    "colab_confidence": float(c["confidence"]), "here_confidence": a["confidence"] / 100}
                   for i, ((row, a), c) in enumerate(zip(test_predictions, theirs))
                   if c["predicted"] != a["label"] or c["true"] != row["class"]]
    gaps = [abs(a["confidence"] / 100 - float(c["confidence"]))
            for (_, a), c in zip(test_predictions, theirs)]
    by_input = {name: [g for g, found in zip(gaps, test_cropped) if found is flag]
                for name, flag in (("face_cropped", True), ("used_whole", False))}
    result["comparison_with_colab"] = {
        "rows": [len(theirs), len(test_predictions)],
        "prediction_or_label_disagreements": len(differences),
        "disagreeing_rows": differences,
        "max_confidence_difference": float(max(gaps)),
        "max_confidence_difference_by_input": {k: float(max(v)) if v else None for k, v in by_input.items()},
        "disagreements_on_photos_used_whole": sum(not test_cropped[d["index"]] for d in differences),
        "confusion_matrix_identical": colab["confusion_matrix"] == result["test"]["confusion_matrix"],
        "accuracy_difference": result["test"]["accuracy"] - colab["accuracy"],
        "macro_f1_difference": result["test"]["macro_f1"] - colab["macro_f1"],
    }
    (out / "rescore_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
