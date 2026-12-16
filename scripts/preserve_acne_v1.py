"""Freeze the trained acne model as 'Acne Model V1' in models/archive/acne_v1/.

Copies weights, labels, preprocessing, training config (metadata), evaluation results,
training history and dataset split information, then writes MANIFEST.json with SHA-256
hashes so any later change to the archive can be detected (see tests/test_model_versions.py).
Refuses to overwrite an existing archive.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = ROOT / "models" / "archive" / "acne_v1"
MODEL_FILES = ["model.keras", "class_labels.json", "preprocessing.json", "metadata.json"]
EVAL_FILES = ["test_metrics.json", "test_report.txt", "test_predictions.csv", "test_confusion_matrix.png",
              "history.json", "training_log.csv", "split.csv", "dataset_stats.json", "model_card.json",
              "accuracy_curve.png", "loss_curve.png", "class_distribution.png"]


def sha(path):
    d = hashlib.sha256()
    d.update(path.read_bytes())
    return d.hexdigest()


def main():
    if ARCHIVE.exists():
        sys.exit(f"{ARCHIVE} already exists; V1 is never overwritten.")
    (ARCHIVE / "evaluation").mkdir(parents=True)
    for name in MODEL_FILES:
        shutil.copy2(ROOT / "models" / "acne" / name, ARCHIVE / name)
    for name in EVAL_FILES:
        shutil.copy2(ROOT / "evaluation" / "acne" / name, ARCHIVE / "evaluation" / name)
    rescore = ROOT / "evaluation" / "acne" / "rescore" / "rescore_report.json"
    if rescore.exists():
        shutil.copy2(rescore, ARCHIVE / "evaluation" / "rescore_report.json")
    files = sorted(p for p in ARCHIVE.rglob("*") if p.is_file())
    manifest = {
        "version": "acne-v1", "name": "Acne Model V1 (baseline)",
        "description": "EfficientNetB0 transfer learning on ACNE04 official fold 0, trained on Colab.",
        "frozen_on": "2026-12-15",
        "status": "Colab-reported results independently re-scored (scripts/rescore_acne_model.py): identical.",
        "files": {str(p.relative_to(ARCHIVE)).replace("\\", "/"): sha(p) for p in files},
    }
    (ARCHIVE / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Archived {len(files)} files to {ARCHIVE}")


if __name__ == "__main__":
    main()
