# Model version history

| Version | Status | What it is |
|---|---|---|
| **Acne Model V1 (baseline)** `acne-v1` | **Live in the app** (`models/acne/`) | EfficientNetB0 transfer learning on ACNE04 official fold 0, trained on Colab, exported 15 Dec 2026 |
| Acne Model V2 candidate `acne-v2-candidate` | **Experimental, not the default.** Trained on Colab (E6 ordinal severity, seed 42), files verified locally 22 Dec 2026. **Validation numbers only; no independent test** | `models/experimental/acne_v2_candidate/`; developer switch `FACESKIN_EXPERIMENTAL_ACNE_V2=1` |
| **Skin Type Model V1** (experimental) | In the app (`models/skin_type/`); **not reliable** | MobileNetV2, trained on Colab 16 Dec 2026 on the cleaned Kaggle set: test 41.7 % (majority guess 41.0 %); every result shown as uncertain |

## Acne Model V1 (frozen copy)

A read-only copy is in `models/archive/acne_v1/`, with a `MANIFEST.json` of SHA-256 hashes. A test
(`tests/test_model_versions.py`) fails if any archived file changes. Contents: `model.keras`
(weights), `class_labels.json`, `preprocessing.json`, `metadata.json` (training configuration),
`evaluation/` (test metrics, predictions, confusion matrix, training history and log, split list,
dataset statistics, independent re-score report).
`scripts/preserve_acne_v1.py` refuses to overwrite an existing archive. The V1 model files are committed
(about 17 MB each).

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

## Acne Model V2 candidate (experimental, 22 December 2026)

**Not released.** V1 is still the live default and nothing in `models/acne/` or `models/archive/` was changed.

| Item | Value |
|---|---|
| Folder | `models/experimental/acne_v2_candidate/` (`model.keras`, `class_labels.json`, `preprocessing.json`, `metadata.json`, `MANIFEST.json`) |
| What changed from V1 | One thing only: an **ordinal** output (three "is the grade above k?" outputs turned into four probabilities by fixed layers), experiment E6. Same EfficientNetB0, same data, same split, same class order |
| Training | Colab, 15 head + 15 fine-tune epochs max, seed 42, temperature 0.85, uncertainty threshold 0.6 |
| Chosen by | Validation data only (3 seeds per experiment; E6 had the best macro-F1 in the table supplied) |
| Model SHA-256 | `335f34b6eb6f0c9fc334fdeed64ed000def1f5741243668064dc8668aed3c841` (17,086,740 bytes) |
| Download | `acne_v2_candidate-20261222T052437Z-1-001.zip`, SHA-256 `adb5f9ca9e57a4fc21a00135fe499f3b36bd00a4b9720e75728ba9af5f5f0e9a`, ZIP integrity test passed |

**Validation results (163 ACNE04 validation photos; not test results):**
accuracy 68.1 %, macro-F1 68.2 %, quadratic kappa 0.802, severe recall 60.0 %, within one grade 99.4 %.
Re-computed on this PC from the model file: **identical to every recorded digit** (`evaluation/acne_v2/local_validation.json`).
V1 on the same 163 photos: accuracy 62.0 %, macro-F1 63.7 %, kappa 0.733, severe recall 75.0 %.
These are not independent results; see [ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md](ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md).

**Weights are not in git.** ACNE04 is "free for academic usage" with no licence file, so the V2 weights are kept out of the
public repository (`.gitignore`). The small files and `MANIFEST.json` are committed. To restore:
copy the folder from Google Drive `FaceSkin/acne_v2_candidate/` (or unzip the download above) into `models/experimental/`, then run
`cd models && sha256sum -c MANIFEST.sha256` and `python scripts/verify_acne_v2.py`. Tests that need the weights skip themselves when absent.

**Experimental mode.** `FACESKIN_EXPERIMENTAL_ACNE_V2=1` (default 0) adds a separate, labelled panel in Results > Technical details with V2's grade
and whether it agrees with V1. It is stored under `analysis["acne_v2_experimental"]`, never in `analysis["acne"]`, goes through the same
clear-skin spot check, shows no accuracy figure, and is not used by the questionnaire, plan, PDF or accept/reject step.

Experiment table, selection reasoning and the severe-recall drop (E0 70.0 % to E6 56.7 %, every seed) are verified in
[MODEL_EVALUATION.md](MODEL_EVALUATION.md). The candidate is E6 seed 42.

**23 December 2026:** candidate `metadata.json` corrected (`class_weight` false; the E6 training path applied no class weights); the model file and the V1 files are unchanged.
E7 (weighted ordinal severity) is prepared as a Colab notebook but has not been run, so no E7 model or result exists: [ACNE_E7_EXPERIMENT.md](ACNE_E7_EXPERIMENT.md).

**E7 (weighted ordinal severity), 23 December 2026: run, verified, rejected.** Fails 3 of 5 pre-set conditions (macro recall, kappa margin, overgrading by two or more grades); it restored
severe recall to 70.0 % but lost most of E6's gains. No E7 model was exported. Current state: **V1 is the default; the V2 candidate (E6 seed 42) stays experimental; no change.** Details: [MODEL_EVALUATION.md](MODEL_EVALUATION.md).
