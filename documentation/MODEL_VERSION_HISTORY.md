# Model version history

| Version | Status | What it is |
|---|---|---|
| **Acne Model V1 (baseline)** `acne-v1` | **Live in the app** (`models/acne/`) | EfficientNetB0 transfer learning on ACNE04 official fold 0, trained on Colab, exported 15 Dec 2026 |
| Acne Model V2 | **Not trained.** Experiment notebook prepared only | `training/FaceSkin_Acne_V2_Training.ipynb` |
| **Skin Type Model V1** (experimental) | In the app (`models/skin_type/`); **not reliable** | MobileNetV2, trained on Colab 16 Dec 2026 on the cleaned Kaggle set: test 41.7 % (majority guess 41.0 %); every result shown as uncertain |

## Acne Model V1 (frozen copy)

A read-only copy is in `models/archive/acne_v1/`, with a `MANIFEST.json` of SHA-256 hashes. A test
(`tests/test_model_versions.py`) fails if any archived file changes. Contents: `model.keras`
(weights), `class_labels.json`, `preprocessing.json`, `metadata.json` (training configuration),
`evaluation/` (test metrics, predictions, confusion matrix, training history and log, split list,
dataset statistics, independent re-score report).
`scripts/preserve_acne_v1.py` refuses to overwrite an existing archive. The model files are not in git
(`.gitignore`); keep a backup of `models/archive/` yourself.

| Item | Value |
|---|---|
| Classes (in this order) | mild, moderate, severe, very_severe |
| Input | 224 x 224 RGB, 0-255, `cv2.INTER_AREA`, whole photo squeezed to a square |
| Training | 2 stages: head 1e-3, then last 30 layers 1e-5; class weights; early stopping on validation loss; seed 42 |
| Data | 941 train / 163 validation / 284 test (ACNE04 official fold 0 after removing 69 duplicates or conflicting images) |
| Temperature / uncertainty threshold | 1.1 / 0.6 |
| Model SHA-256 | recorded in the manifest and in `evaluation/acne/rescore/rescore_report.json` |

**Results (284 held-out ACNE04 images):** accuracy 57.0 %, macro precision 56.1 %, macro recall 59.7 %,
macro F1 56.3 %. Independently re-scored on 15 Dec 2026: identical (see
[MODEL_EVALUATION.md](MODEL_EVALUATION.md)). These describe the classifier on ACNE04 photos only.

## Rules for new versions

1. A new model goes in its own folder (for example `models/candidates/acne_v2/`); `models/acne/` is only
   replaced after a comparison on a **new independent test set** and after the V1 archive exists.
2. Update `model_version` and `model_name` in `metadata.json`; the app shows the name next to the accuracy
   and in the PDF.
3. Record the version, data, settings and measured results here. No result is written before it is measured.

## Skin Type Model V1

| Item | Value |
|---|---|
| Classes (in this order) | dry, normal, oily |
| Input | 224 x 224 RGB, 0-255, face crop (whole photo if no face in training) |
| Data | 725 / 156 / 156, seed 42, no person IDs |
| Temperature / uncertainty threshold | 5.0 / 0.6 |
| Training versions | TensorFlow 2.22.0, Keras 3.16.0, Python 3.13 (Colab) |
| Model SHA-256 | `088495c2d2ce5a91974c35976350e70f35c8af13ad6eb4e68250c00d2512b16b` |
| Source | `skin_type_results.zip`; the model is not in git, so keep that file as the backup |
| Results | [MODEL_EVALUATION.md](MODEL_EVALUATION.md) |
