# Pre-training audit: ACNE04 preparation and the Colab notebook

Done on 15 December 2026, before any training. Numbers come from `scripts/audit_acne04.py`
(`evaluation/acne/dataset/audit.json`, `excluded_images.csv`). No model has been trained and
no accuracy figure exists.

## 1. Where the 69 missing images went

Official fold-0 lists: 1,457 images (1,165 trainval + 292 test). Usable: 1,388. 1,457 - 69 = 1,388 (checked by the script).

| Reason | Images |
|---|---|
| Exact duplicate files (same bytes, same grade); one copy is kept | 30 |
| Same picture listed under **different grades** (8 groups, **all copies** dropped because one grade must be wrong) | 16 |
| Training images that look like a test image (same picture fingerprint); removed from training so the test set stays clean | 23 |
| **Total excluded** | **69** |

Per-file reasons: `evaluation/acne/dataset/excluded_images.csv`.

## 2-3. Which counts the notebook uses (raw vs cleaned)

| | Train | Validation | Test | Total |
|---|---|---|---|---|
| **Raw** official lists (what notebook section 6 prints) | 1,165 trainval | - | 292 | 1,457 |
| **Cleaned** (what training uses, section 7) | 941 | 163 | 284 | 1,388 |

The 1,165 / 292 in the instructions are the raw list sizes, printed *before* cleaning. Training
uses the cleaned sets: 941 + 163 = 1,104 from the raw trainval after removals (1,165 - 61 =
1,104), and 284 test (292 - 8). Validation is a 15% group-wise slice of cleaned trainval. A new notebook cell prints the cleaned sizes and warns
if they differ from 941 / 163 / 284. The same code path ran locally on the real files and
produced exactly these sizes.

## 4. Leakage between splits (recomputed independently)

| Check | train/val | train/test | val/test |
|---|---|---|---|
| Same file name | 0 | 0 | 0 |
| Identical bytes (SHA-256) | 0 | 0 | 0 |
| Pipeline group (duplicate / near-duplicate set) | 0 | 0 | 0 |
| Pairs within 3 bits of a second fingerprint | 0 | 0 | 0 |

Also: none of the 69 excluded images is in any split; no conflicting-grade image is in any
split; training/validation files are all from the official trainval list and test files all
from the official test list.

**Residual risk (not fixed, cannot be without patient IDs):** pairs within 6 bits of the second
fingerprint: 85 (train/val), 194 (train/test), 33 (val/test). These are *similar-looking*
pictures, often the same patient from a slightly different angle; they were not reviewed one by
one. They mean test accuracy is probably optimistic.

## 5. Class imbalance uses training data only

`class_weights(y_train)` is computed from the training labels after the split:
mild 0.71, moderate 0.58, severe 1.99, very severe 2.74 (counts 331 / 406 / 118 / 86).
Validation and test images are not counted. Augmentation layers sit inside the training model
and are inactive for validation, test and the app.

## 6. Preprocessing: training vs the Flask app

| Step | Training | App |
|---|---|---|
| Source picture | whole ACNE04 photo | face crop from the app's detector, 15% margin (`preprocessing.FACE_MARGIN`) |
| Colour order, resize, dtype | RGB, `INTER_AREA` to 224 x 224, uint8 then float 0-255 | same function `to_model_input`, float32 0-255 |
| Pixel scaling | layer inside the model | same model |

A test (`test_training_and_app_prepare_pixels_identically`) feeds one picture through both
paths and requires identical arrays. The model refuses to load if its saved preprocessing
settings differ from the app's.

**Not identical, by necessity:** the *framing*. Training sees whole side-view photos (hair,
neck, background included); the app sees a tight front-face crop. This is measured and
explained in [ACNE04_DATASET.md](ACNE04_DATASET.md) and is a reason selfie accuracy may be
lower than the test score.

## 7. The test set is not used for choosing anything

- `train_model` sees only train and validation arrays (a test asserts the word "test" does not
  occur in it). Checkpoints, early stopping and learning-rate changes use validation loss.
- The temperature (confidence calibration) is fitted on validation, then the test set is
  evaluated once in `finish()`.
- Limit: nothing technically stops a person from re-running section 10 after changing settings.
  The notebook says to run it once; if you re-run after changes, the test result is no longer
  an unbiased estimate and must be reported that way.

## 8. Checkpoints and resume

Per-epoch progress is saved on Drive (`FaceSkin/acne_training_state`): best-epoch weights,
end-of-stage-1 weights, the log, and a Keras backup (model + epoch). Tested with a simulated
disconnect (epoch 2 of 4): the resumed run completed with no repeated or missing epoch, and a
finished run is not trained twice. Saved progress is ignored automatically if data or
settings changed. Limits: Adam's momentum restarts after a resume (a Keras warning is shown),
and the early-stopping counter restarts. Tested locally only, not on Colab.

## 9. Risks that remain (documented, not removable)

| Risk | Effect | Where it is handled |
|---|---|---|
| **No patient IDs** | Same person can be in train and test; test score optimistic (see 194 close pairs above) | Exact and near-identical copies are separated; stated in every report |
| **Side-view photos** (about 70 degrees) | App takes front photos; accuracy on selfies unknown and probably lower | Warning stored in model notes; needs consented front photos to measure |
| **Watermarks / web images** in many very-severe photos | Model may learn the watermark or photo style, not acne | Visual observation only; look at the misclassified-image sheet after training (no heat-map tool is built) |
| **Class-dependent image sources** (clinic-style mild/moderate, varied very-severe) | Inflated score for severe grades | Same |
| Small severe (173) and very severe (128) classes | Noisy per-class scores | Per-class results and macro F1 reported, not only accuracy |
| Narrow population | Unknown behaviour on other skin tones | Stated limitation |

## 10. Clear-skin faces (ACNE04 has no "no acne" class)

The model can only answer mild, moderate, severe or very severe, so it would grade a clear
face too, possibly with high confidence. The app does **not** rely on confidence. A grade is
shown only if two independent things agree:

1. the acne model returns a grade, **and**
2. a separate colour check (`modules/clear_skin_check.py`, no neural network) finds at least 3
   small red spots on the forehead, cheeks or chin that stand out from the surrounding skin.

If there are no such spots, the grade is **withheld**, the page and PDF say "the acne model
cannot recognise clear skin", and the skincare and diet engines fall back to the user's own
answer (or "unknown"). A self-reported "none" always overrides the model. When a grade is shown
it carries the note "This grade assumes acne is present."

Tested: a smooth skin patch gives no evidence and red spots do; a real face photo with no acne
(the astronaut fixture) gets no grade even from a stand-in model that says 99% very severe.

**Limits, stated plainly:** the check's thresholds are first guesses and have **not** been
validated on clear-skin photos, different skin tones or lighting. Freckles, moles, make-up or
a flushed cheek may be counted as spots (a clear face could then still receive a grade), and
flat or pale acne may be missed (a grade is then withheld, the safer error). A proper fix
needs consented, labelled clear-skin photos, either to tune this check or to add a real
clear-skin class.

## 11-12. Tests and bundle

Full suite: see PROJECT_STATUS.md. The Colab bundle was regenerated after these changes
(it now includes the clear-skin module).
