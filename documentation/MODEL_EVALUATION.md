# Model evaluation

## Model results

Both models are trained. **Neither is reliable enough to guide anyone on its own.**

| Model | Dataset | Test images | Accuracy | Macro F1 | Majority-class guess |
|---|---|---|---|---|---|
| Skin type (MobileNetV2) | cleaned Kaggle set | 156 | **41.7 %** (39.7 % re-scored here) | **41.4 %** (39.2 %) | 41.0 % |
| Acne severity (EfficientNetB0) | ACNE04, official fold 0 | 284 | **57.0 %** | **56.3 %** | 42.6 % |

Source: `evaluation/acne/test_metrics.json`, produced by the Colab run (TensorFlow 2.22, Keras
3.16). Split: 941 train / 163 validation / 284 test, seed 42, no image or duplicate group in more
than one split. Splits keep duplicate groups together (checked in TRAINING_AUDIT.md). The log does not record
how often the test set was looked at, so no claim is made about that; `subject_split` is false:
the split was not made by person, so the same person could appear in training and test, which
can make results look better than they are.

### Acne severity: test set (284 images)

| Class | Precision | Recall | F1 | Images |
|---|---|---|---|---|
| mild | 0.710 | 0.696 | 0.703 | 102 |
| moderate | 0.643 | 0.446 | 0.527 | 121 |
| severe | 0.257 | 0.514 | 0.343 | 35 |
| very severe | 0.633 | 0.731 | 0.679 | 26 |
| **macro average** | 0.561 | 0.597 | 0.563 | 284 |
| weighted average | 0.619 | 0.570 | 0.581 | 284 |

Confusion matrix (rows = true grade, columns = predicted):

| true \ predicted | mild | moderate | severe | very severe |
|---|---|---|---|---|
| mild | **71** | 21 | 10 | 0 |
| moderate | 27 | **54** | 36 | 4 |
| severe | 2 | 8 | **18** | 7 |
| very severe | 0 | 1 | 6 | **19** |

Counted from that matrix: 162 of 284 correct (57.0 %); 105 more were wrong by one grade; 17 by
two grades; none by three. So **94 % are within one grade**, but exact grading is unreliable.
With 284 images the 95 % margin on accuracy is roughly +/- 6 points.

### Confidence

With the saved temperature (1.1) and threshold (0.6), the app shows a grade as "certain" for
46.5 % of test images; those are right 66.7 % of the time. The other 53.5 % are shown as
"Uncertain" and the app uses the person's own answer instead.

### Per-class reading

- **mild** is best (F1 0.70). **very severe** is next (0.68) but has only 26 test images, so
  that figure is noisy.
- **moderate** is the weak spot: only 44.6 % found. 36 of 121 were called severe and 27 mild.
- **severe** has the lowest precision (0.26): the model over-predicts it, mostly from moderate
  cases (36 of 70 "severe" predictions were really moderate). Treat a "severe" grade with care.
- The classes are imbalanced (121 moderate vs 26 very severe), which is why macro F1 (56.3 %) is
  reported alongside accuracy.

### Overfitting

From `training_log.csv` (two stages: 20 epochs at learning rate 1e-3, then 15 at 1e-5):

| Point | Train accuracy | Validation accuracy | Train loss | Validation loss |
|---|---|---|---|---|
| End of stage 1 (epoch 20) | 69.8 % | 55.2 % | 0.663 | 0.966 |
| End of stage 2 (epoch 35) | 74.7 % | 61.3 % | 0.523 | 0.863 (best 0.852) |
| Held-out test | - | 57.0 % | - | - |

- Training is about 13 points above validation: **moderate overfitting**, not severe. Validation
  loss kept falling to the end instead of rising, so training did not clearly start to memorise.
- Validation (61 %) to test (57 %) is a 4-point drop; with only 163 validation images that is
  within normal noise, but it means the validation number is slightly optimistic.
- The limit looks like data and label noise (ACNE04 has 1,388 usable images and grading is
  subjective), not too long a run. More data, subject-level splitting and repeated folds would
  be the next steps; none has been done.

### What these results do NOT show

- ACNE04 photos are close-ups taken from the side; the app sends it a face crop from a front
  photo. **No result exists for selfies or webcam images.**
- Every ACNE04 image has acne. The model has never seen clear skin, so it cannot say "none".
  The app's spot check for this is experimental and its thresholds are unvalidated.
- Skin tone, age and lighting were not measured, so nothing can be said about fairness.
- The numbers are one run on one split (fold 0), not averaged over several.

## Files produced in `evaluation/<model>/`

| File | Meaning |
|---|---|
| `dataset_stats.json`, `class_distribution.png` | Images per class and per split, problems found |
| `split.csv` | Which picture went where |
| `training_log.csv`, `history.json` | Every epoch |
| `loss_curve.png`, `accuracy_curve.png` | Training against validation |
| `test_metrics.json`, `test_report.txt` | Accuracy, precision, recall, F1 per class, macro F1 |
| `test_confusion_matrix.png` | Which classes are mixed up |
| `model_card.json` | Dataset, settings, versions |

## How to read them

- **Macro F1** treats every class equally, so a rare class cannot be hidden.
- A big gap between training and validation curves means overfitting.
- Report the dataset name, number of test images and whether splits were by person.
- Do not change settings after seeing the test result and then quote it again.

## Fairness

```
python training/evaluate_models.py skin_type --groups groups.csv
```

`groups.csv` has columns `path,group` (skin tone, lighting, camera). Run it on the computer
where the training pictures are.

## OpenCV measurements under changed lighting

`python scripts/check_robustness.py --photos <folder>` changes each photo (darker, brighter,
warm light, side shadow, blur) and records what happens. So far it has been run on **one**
public test photo (results in `evaluation/opencv/`). That shows how the code behaves, not how
well it works for people in general.

On that photo, with the blur and face-size limits relaxed:

| Change | Accepted | Change in redness (a*) | Change in brightness (L*) |
|---|---|---|---|
| Much darker | yes | +13.1 | -35.0 |
| Warm light | yes | +6.5 | +1.9 |
| Side shadow | yes | -2.4 | -20.9 |
| Much brighter | no, asked to retake | - | - |
| Blurred (sharpness 30.5) | yes here; the normal limit of 45 would reject it | -0.3 | +0.8 |

**Conclusion:** redness and brightness depend strongly on lighting. They must not be
compared between photos or people. None of the measurements is clinically validated.


## Independent re-scoring of Acne Model V1 (15 December 2026)

`python scripts/rescore_acne_model.py` re-computes the test result from `models/acne/model.keras` and the
official ACNE04 `NNEW_test_0.txt` list, with its own image reading and scikit-learn metrics (not the training
code). Report: `evaluation/acne/rescore/rescore_report.json`.

| Check | Result |
|---|---|
| Model file | 17,079,407 bytes; SHA-256 recorded in the report and in `models/archive/acne_v1/MANIFEST.json` |
| Class labels, saved preprocessing | Match metadata and the app's preprocessing; class order is ascending severity |
| Split | 941 / 163 / 284; no file overlap between splits; every test image is in the official test list; no train/validation image is |
| Dropped from the official test list | 8 of 292 (duplicates or conflicting grades, already documented in TRAINING_AUDIT.md) |
| Class mapping | All 284 test labels equal the official list grade |
| Noted discrepancy | 9 test images have a file name grade (e.g. `levle1_...`) different from the official list grade. The official list was used. This is label noise in the source data, not a pipeline fault |
| Probabilities | Sum to 1 (max error 1.2e-7); largest difference from Colab's confidences 0.0005 (rounding to 3 decimals) |
| Predictions | **284 of 284 identical** to Colab's `test_predictions.csv` |
| Accuracy, macro precision, recall, F1 | **Identical to Colab** (57.04 %, 56.08 %, 59.69 %, 56.28 %); confusion matrix identical |

**What this proves:** the exported file reproduces what Colab reported, on the same 284 ACNE04 images.
**What it does not prove:** anything about the whole application. The application adds face detection, a face crop
with margin, image-quality rejection and the experimental clear-skin check, none of which the classifier test
covers, and ACNE04 contains no selfies, clear skin or varied skin tones. Matching numbers do not mean the
57 % holds for real users; it is probably optimistic (no patient IDs). Application-level behaviour is in
[REAL_WORLD_TESTING.md](REAL_WORLD_TESTING.md).

## Skin type (trained on Colab, 16 December 2026): no useful signal

**Result: the model is close to guessing.** On the test set it got 65 of 156 right; always answering
"normal" gets 64. The 95 % range of its accuracy is about 34-50 %, which includes that baseline. On the
validation photos it was below random guessing (33 %). Do not present it as a working skin type detector.

Data: 725 train / 156 validation / 156 test, no source photo in two splits
([SKIN_TYPE_DATASET.md](SKIN_TYPE_DATASET.md)). Source of the figures: `evaluation/skin_type/`.

### Test set (Colab)

| Class | Precision | Recall | F1 | Images |
|---|---|---|---|---|
| dry | 0.412 | 0.457 | 0.433 | 46 |
| normal | 0.500 | 0.422 | 0.458 | 64 |
| oily | 0.333 | 0.370 | 0.351 | 46 |
| **macro average** | **0.415** | **0.416** | **0.414** | 156 |

| true \ predicted | dry | normal | oily |
|---|---|---|---|
| dry | **21** | 12 | 13 |
| normal | 16 | **27** | 21 |
| oily | 14 | 15 | **17** |

### Train, validation and test with the exported model

Re-computed on this computer without augmentation (`evaluation/skin_type/rescore/rescore_report.json`):

| Split | Accuracy | Macro F1 | Log loss before calibration |
|---|---|---|---|
| train (725) | 45.0 % | 44.6 % | 1.048 |
| validation (156) | 29.5 % | 28.9 % | 1.218 |
| test (156) | 39.7 % | 39.2 % | 1.139 |

A model that gives every class one third has a log loss of 1.099.

### Training history and overfitting

The head stage stopped after 9 epochs and fine-tuning after 8 (early stopping). Fine-tuning never
improved on the best validation loss, so **the exported model is the 3rd epoch of the head stage**:
training accuracy 42.3 %, validation accuracy 28.8 %, training loss 1.080, validation loss 1.225 (as
logged during training). In later epochs training accuracy rose to 62.9 % while validation accuracy
stayed near 30-34 % and validation loss rose to 1.34: the network memorised training pictures without
learning anything that carries over. The exported early epoch is under-fitted rather than over-fitted.
The most likely cause is the data: inconsistent labels, graphics and advertising photos, and skin
type being hard to see in a photo. This is a judgement, not something the run proves. The same
training code learned the acne task, which argues against a code fault.

### Confidence calibration

Temperature 5.0 (the **largest value the search allows**, meaning the raw confidence was not
trustworthy). Expected calibration error 0.093 before and 0.054 after; log loss 1.138 and 1.087. After
calibration the highest test confidence is about 52 %, below the 60 % threshold, so **every test result
is shown as "Uncertain"** and none is used for advice. The threshold was not lowered.

### Independent re-scoring

`scripts/rescore_skin_model.py` predicts the 156 test photos through the app's own loader and computes
the metrics itself. **It does not match exactly:** 5 predictions differ (62 correct here, 65 on Colab),
with confidences within 0.017. All 31 photos used whole score identically; every difference is on a
face-cropped photo. So labels, preprocessing code and model agree, and the face crop differs between
the two computers, most likely because Colab has another OpenCV version (not recorded in this export;
future exports record it). All five flips are near-ties at about 34-35 % confidence.

### App pipeline on the same photos

`scripts/check_app_pipeline.py` ran the complete app logic on the 156 test photos (automated, not a
user test): 64 passed the app's checks; 92 were rejected (35 face too small, 31 no face, 13 head
turned, 5 blurry, 4 region not visible, 2 two faces, 2 no landmarks). Skin result matched the dataset
label on 26 of the 64; none was shown as certain. The acne grade was shown for 5 and withheld for 59
(these photos have no acne labels, so it is not scored). No errors; 5 PDF reports were built.

## Acne V2 candidate: local verification (22 December 2026)

`python scripts/verify_acne_v2.py` (own image reading, scikit-learn metrics; the 284 test photos are never opened).
Report: `evaluation/acne_v2/local_validation.json`. **These are validation results.**

| Metric (163 validation photos) | V1 | V2 candidate | Colab figure for V2 |
|---|---:|---:|---:|
| Accuracy | 62.0 % | 68.1 % | 68.1 % (identical) |
| Macro-F1 | 63.7 % | 68.2 % | 68.2 % (identical) |
| Quadratic kappa | 0.733 | 0.802 | 0.802 (identical) |
| Within one grade | 96.3 % | 99.4 % | 99.4 % (identical) |
| Severe recall (20 photos) | 75.0 % | **60.0 %** | 60.0 % (identical) |
| Very severe recall (16 photos) | 81.3 % | 81.3 % | not recorded |
| Mean confidence / share below 0.6 | 61.8 % / 51 % | 69.7 % / 26 % | |

Notes:
* **No Colab/local difference was found.** Batch size 1 and 32 give the same grades; five repeat runs give identical probabilities.
* The experiment table is now verified: see the next section.
* Confusion matrix (rows true, columns predicted; mild, moderate, severe, very severe): V2 [[33,24,0,0],[12,53,5,0],[0,3,12,5],[0,1,2,13]].
  V2 rarely over-calls moderate as severe (5 vs V1's 19) but calls more mild photos moderate (24 vs 17).
* Temperature 0.85 is what validation prefers (best of 0.5 to 2.0), cross-entropy 0.686 raw, 0.679 calibrated.
* Mirroring a photo changes V2's grade for 13.5 % of the photos (never by more than one grade).
* Unusable images (all black, all white, noise, 1x1 pixel) get a confident "mild" from the **model**. V1 behaves the same. They are stopped
  earlier in the app by face detection and the quality checks; the model must never be called on an unchecked image.
* Speed on this PC (CPU only, TensorFlow 2.22): about 4.6 s per image for V2 and 3.4 s for V1 in a repeat-call test, 3.7 s to load. Both
  models have the same architecture; the absolute time is slow on this machine and the V1/V2 gap is likely noise. Not measured on a GPU or another PC.
* Compatible with the existing OpenCV pipeline: same input (224 x 224 RGB, 0-255, INTER_AREA), same class order, same loader checks.
  Colab trained V2 on whole ACNE04 photos (`face_crop: false`), like V1; the app feeds it a face crop, as it does V1.

## Acne V2 experiments: verified results (22 December 2026)

Source: `acne_v2_experiments-20261222T060512Z-1-001.zip` (9,005 bytes, SHA-256 `9893fe48bbad19638b3f7e820ef0165337d4c609471c9e64fa8a31821e0c5c0e`, integrity test passed).
Its 12 run files and `summary_validation.csv` are copied to `evaluation/acne_v2/experiments/`. `python scripts/summarise_acne_v2_experiments.py` recomputes everything from the 12 files:
**no difference from `summary_validation.csv`, and every run's settings equal `training/acne_v2.py`**, each marked "validation only". Mean +/- standard deviation over seeds 7, 42, 123.
**All numbers are validation results (163 photos), not test results.**

| Experiment | Accuracy | Macro-F1 | Quad. kappa | Severe recall | Within one grade |
|---|---:|---:|---:|---:|---:|
| E0 baseline (V1 recipe) | 61.6 +/- 2.1 % | 62.6 +/- 1.8 % | 0.738 +/- 0.010 | **70.0 +/- 4.1 %** | 96.5 % |
| E3 dropout 0.5 + label smoothing | 60.9 +/- 2.0 % | 61.7 +/- 2.1 % | 0.732 +/- 0.015 | 68.3 +/- 6.2 % | 96.5 % |
| E5 no class weights | 67.1 +/- 1.0 % | 65.4 +/- 1.5 % | 0.785 +/- 0.011 | 53.3 +/- 4.7 % | 99.0 % |
| **E6 ordinal severity** | **68.1 +/- 0.0 %** | **67.7 +/- 0.6 %** | **0.800 +/- 0.002** | 56.7 +/- 4.7 % | **99.4 %** |

![Validation accuracy](../evaluation/acne_v2/validation_accuracy_chart.png)

Per seed (7 / 42 / 123): accuracy E0 60.7 / 64.4 / 59.5 %, E6 68.1 / 68.1 / 68.1 %; severe recall E0 65 / 75 / 70 %, E6 50 / 60 / 60 %.

**Against what was reported earlier:** every number in the Colab table matches (E0 61.6, E3 60.9, E5 67.1, E6 68.1 %; macro-F1 62.6, 65.4, 67.7; kappa 0.738, 0.785, 0.800; severe recall 70.0, 68.3, 53.3, 56.7 %). The one gap is E3's macro-F1, which was "to verify": it is **61.7 %**.
The candidate exported for the app is E6 seed 42 (accuracy 68.1 %, severe recall 60.0 %, tied for the best severe recall of the three E6 seeds).

**Was E6 a reasonable choice?** For the stated goal (overall grade accuracy and agreement), yes: it has the best accuracy, macro-F1, kappa and within-one-grade, and it beat E0 **on every seed**
(accuracy +3.7 to +8.6 points, kappa +0.05 to +0.07). It has the smallest spread between seeds. Cautions: (1) E6 and E5 differ by about one point, inside E5's spread, so E6 is not clearly better than simply dropping class weights;
(2) all seeds use the same 163 photos, so agreement across seeds does not measure how the model behaves on new photos; the weights were also kept at the best validation loss, so the figures are a little optimistic;
(3) E6 was chosen on overall scores, and **severe recall was not a selection criterion**.

**Reduction in severe recall.** E0 70.0 % -> E6 56.7 % (mean), 13.3 points lower; lower on every seed (-10, -15, -15 points, i.e. 2 to 3 of the 20 severe photos).
V1 as shipped has 75.0 % on the same photos (a different training run from E0). E5 shows the same drop (53.3 %).
**Likely cause (from the code, not tested):** `training/acne_v2.py` sets `class_weight = None` whenever `ordinal` is on, so E6 trained without class weights like E5, even though its `metadata.json` lists `"class_weight": true`.
Without weights, the smaller severe class (20 photos here) is under-called. That `metadata.json` entry was misleading and was corrected on 23 December 2026 (original value recorded in the file). The follow-up experiment, E7 (ordinal loss with class weights), is prepared but **not yet run**: [ACNE_E7_EXPERIMENT.md](ACNE_E7_EXPERIMENT.md).

**Limits.** 163 photos; severe has 20 (one photo = 5 points); ACNE04 has no patient IDs; photos are side-view close-ups. Seed spread shows training noise, not uncertainty about new photos.
Independent evaluation is still required before any change of default: [ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md](ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md).

## E7 weighted ordinal severity: verified results and decision (23 December 2026)

Source: `acne_e7_experiments.zip` (65,874 bytes, SHA-256 `8d1a35aeadb27986d328fc11a050cdcfd45163ab15e57a8cde4c3a98ee058441`, integrity test passed, original kept in Downloads).
Nine run files (E0, E6, E7 x seeds 7, 42, 123) are in `evaluation/acne_e7/runs/`; `python scripts/verify_e7_results.py` recomputes everything from them
(`evaluation/acne_e7/e7_verified.json`, `e7_comparison_chart.png`, `e7_confusion_matrices.png`). **All numbers are validation results on the same 163 photos, not test results.**

**Checks.** All 9 runs present; each marked validation only; settings equal `training/acne_v2.py`; full-length schedule (15 + 15 epochs), seeds 7/42/123 only (a quick local test would show 1 epoch and seed 1);
weighting applied as intended: **E0 class weights, E6 none, E7 ordinal sample weights**; accuracy, kappa, severe recall and confusion matrices recomputed from the saved probabilities agree with the files to 1e-9; the 163 validation photos have the earlier class counts
(57 / 70 / 20 / 16), and **E0 and E6 reproduced their earlier records exactly** (difference 0.0 on every metric, every seed), which also shows the split is the same.
That is strong evidence the notebook ran the real full training, but the files do not record a GPU or a run time, so "ran on a GPU" itself is inferred, not proven.

| Mean +/- SD over 3 seeds | E0 baseline | E6 ordinal | E7 weighted ordinal |
|---|---:|---:|---:|
| Accuracy | 61.6 +/- 2.1 % | **68.1 +/- 0.0 %** | 62.4 +/- 3.6 % |
| Macro precision | 61.9 +/- 1.7 % | **68.6 +/- 0.4 %** | 62.3 +/- 2.1 % |
| Macro recall | 67.0 +/- 1.9 % | **68.0 +/- 0.8 %** | 67.4 +/- 2.2 % |
| Macro F1 | 62.6 +/- 1.8 % | **67.7 +/- 0.6 %** | 63.2 +/- 2.7 % |
| Quadratic kappa | 0.738 +/- 0.010 | **0.800 +/- 0.002** | 0.773 +/- 0.014 |
| Mild recall | **64.9 %** | 56.1 % | 62.6 % |
| Moderate recall | 51.9 % | **78.1 %** | 55.7 % |
| Severe recall | 70.0 +/- 4.1 % | 56.7 +/- 4.7 % | **70.0 +/- 0.0 %** |
| Very severe recall | 81.2 % | 81.2 % | 81.2 % |
| Severe-or-above caught as either | 92.6 % | 87.0 % | **97.2 %** |
| Within one grade | 96.5 % | **99.4 %** | 98.6 % |
| Undergrading rate | 10.8 % | 10.4 % | **9.8 %** |
| Overgrading rate | 27.6 % | **21.5 %** | 27.8 % |
| Overgraded by 2 or more grades | 2.9 % | **0.0 %** | 1.4 % |
| Calibration: ECE / NLL / Brier (T = 1) | 0.093 / 0.871 / 0.524 | **0.067 / 0.680 / 0.426** | 0.070 / 0.800 / 0.495 |
| Share confident (0.6 or more) / accuracy when confident | 49 % / 68.0 % | 66 % / **75.4 %** | 45 % / 70.4 % |

Pooled confusion matrices (3 seeds; rows true mild, moderate, severe, very severe; columns predicted):
E0 [[111,48,12,0],[39,109,60,2],[0,5,42,13],[0,3,6,39]]; E6 [[96,75,0,0],[31,164,15,0],[0,11,34,15],[0,3,6,39]]; E7 [[107,58,6,0],[36,117,56,1],[0,3,42,15],[0,0,9,39]].

![E0 vs E6 vs E7](../evaluation/acne_e7/e7_comparison_chart.png)
![Confusion matrices](../evaluation/acne_e7/e7_confusion_matrices.png)

**Decision rule (written in the notebook and in ACNE_E7_EXPERIMENT.md before the run; unrounded means over seeds):**

| # | Condition | E7 | Threshold | Result |
|---|---|---:|---:|---|
| 1 | Severe recall higher than E6 | 0.70000 | > 0.56667 | **PASS** |
| 2 | Macro recall higher than E6 | 0.67384 | > 0.68038 | **FAIL** |
| 3 | Kappa not lower than E6 by more than 0.02 | 0.77321 | >= 0.77955 | **FAIL** (short by 0.0063) |
| 4 | Overgrading by 2 or more grades does not increase | 0.01431 | <= 0.00000 | **FAIL** |
| 5 | Severe recall not below E0 mean minus its SD | 0.70000 | >= 0.65918 | **PASS** |

**Decision: E7 fails (3 of 5 conditions). It is not carried forward. V1 stays the default, the existing V2 candidate (E6 seed 42) stays experimental and unchanged, no E7 model is exported, and no further training experiment is planned.**

**What the numbers say.** Weighting did what it was meant to do for severe acne: severe recall came back from 56.7 % to 70.0 % (the same as E0) and 97 % of severe-or-very-severe photos were caught as one of the two.
But it also gave back almost everything ordinal training had gained: E7's accuracy (62.4 %), kappa, calibration and moderate recall (55.7 % against E6's 78.1 %) are close to E0, and it again overgrades (27.8 %) and sometimes by two grades.
E7's results also vary more between seeds (accuracy 59.5 to 67.5 %). On 163 photos with 20 severe, the gap in macro recall (0.65 points) is smaller than the seed spread, so E6 and E7 are not clearly different on that measure; the rule is still applied as written.
**There is a real trade-off, not a free improvement:** E6 grades the middle grades better and rarely makes large errors; E7 (like E0 and V1) misses fewer severe cases. Which matters more is a clinical choice that validation numbers on 163 photos cannot settle.
**None of this is independent or real-world accuracy.**
