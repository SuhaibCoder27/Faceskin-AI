# Why Acne Model V1 reaches only 57 %, and what to try (evidence first)

Nothing below is a promise. No V2 result exists. Evidence marked **measured** comes from files in this project
(`evaluation/acne/`, re-scored on 15 Dec 2026); **documented** comes from [ACNE04_DATASET.md](ACNE04_DATASET.md);
**not checked** means no evidence yet.

## 1. What the evidence says

| Factor | Evidence | Weight as a cause |
|---|---|---|
| Neighbouring grades are hard to separate | **Measured.** 94.0 % of predictions are within one grade. Moderate is called mild in 27 of 121 images (22 %) and severe in 36 (30 %). Severe: recall 51 %, precision 26 % (35 true, 70 predicted). | **Strong.** Most error is between adjacent grades. Grades come from lesion counts (1-5, 6-20, 21-50, >50), so a photo with 20 or 22 lesions is almost the same picture with different labels. |
| Label noise | **Measured.** In the 284 test images, 9 (3 %) have a file name whose grade differs from the official list grade. The authors' lists were used. Grades are counted from a side view, so hidden lesions affect the grade. | **Moderate.** Sets a ceiling nobody can measure without a second labeller. |
| Class imbalance | **Measured.** 490 mild, 597 moderate, 173 severe, 128 very severe (ratio 4.7). Class weights were already used. Severe is over-predicted (precision 26 %), a known side effect of heavy weights. | **Moderate.** Weights may be too strong for severe; compare with no weights (experiment E5). |
| Overfitting | **Measured.** Train 74.7 % vs validation 61.3 %; validation loss about 0.86 against training loss 0.52. | **Moderate.** Only 941 training photos. More regularisation or less fine-tuning may help (E2, E3). |
| Small validation and test sets | **Measured.** 163 validation, 284 test. A 57 % score on 284 images has a 95 % interval of roughly +/- 6 points. Severe has 35 and very severe 26 test images. | Limits what can be concluded, not a cause. Small differences between models are noise. |
| Patient overlap | **Documented:** no patient IDs; the sample sheet shows what looks like the same patient several times. **Measured:** no exact or near duplicates (<= 3 bits) across splits, but 194 train-test pairs within 6 bits. | Makes 57 % **optimistic**, not low. Real-world accuracy is probably lower. |
| Class-dependent photo source / watermarks | **Documented:** mild and moderate look like clinic photos; severe and very severe more often have watermarks and other backgrounds. **Not checked** numerically. | Could inflate severe results by letting the model learn the source. A checkable test: mask the image border and see whether severe recall falls. |
| Side view vs front view | **Documented.** ACNE04 is side-view close-ups; the app sends front-face crops. **Not tested** on selfies. | Real-world accuracy risk. Cannot be fixed with this dataset. |
| Training vs inference framing | **Measured:** the model was trained on whole ACNE04 photos with no face crop. The app gives it a face crop with a 15 % margin. | Mismatch is intentional but unmeasured. The model never saw front-face crops. |
| Image resolution | Photos are median 3112 x 3456 px and are squeezed to 224. Small lesions may vanish. **Not tested.** | Plausible; test 300 px input with EfficientNetB3 or tiles, **but it needs a matching app change**. |
| Learning rate / augmentation / architecture | Not tested; V1 used one setting. | Unknown. Experiments E1, E2, E10, E8, E9. |
| Confidence calibration | **Measured (descriptive, on test):** gap between confidence and accuracy about 4.5 points. Confidence 0.8 or above: 78 % right (46 images). Below 0.5: 42 % right (73 images). | Calibration is **not** the problem; the model is weak, and the 0.6 threshold behaves sensibly. |

## 2. Priorities (supported by evidence)

1. **Ordinal head (E6) and class-weight choice (E4, E5).** The errors are adjacent-grade errors and severe is
   over-predicted; metrics that respect order (quadratic kappa, within-one) fit the data.
2. **Regularisation and less aggressive fine-tuning (E2, E3).** Train-validation gap is 13 points.
3. **Learning-rate schedule (E1) and architecture (E10, ResNet50).** Cheap to try, uncertain benefit.
4. **Augmentation strength (E8, E9).** Cheap, uncertain.
5. **Higher resolution and consistent framing.** Possibly large effect but need app and preprocessing changes; do only after steps 1-4.
6. **Better data (the largest likely gain, not an experiment).** Front-view photos labelled by a dermatologist, with person IDs. Collect a **new independent test set**.

## 3. How V2 is compared

`training/FaceSkin_Acne_V2_Training.ipynb` (code in `training/acne_v2.py`) runs one change per experiment
against a control (E0 = V1 recipe), three seeds each, on **validation data only**, reporting mean and spread of
accuracy, macro F1, quadratic kappa, severe recall and within-one-grade. It saves a candidate to a separate Drive
folder and never touches `models/acne/`. Its test-set cell is intentionally absent.

## 4. Why a new test set is needed

The 284 test images already produced V1's reported numbers. Choosing between V1 and V2 on them would make the
winner look better than it is. An unbiased comparison needs new photos from **different people**, front-facing,
labelled by a dermatologist (ideally two labellers), never used for tuning. Until then, any V2 result is
validation-only and provisional.

## 5. Not done in this session

No V2 training, no resolution experiments, no watermark/border-masking test, no front-view evaluation, no
second labeller. See [MODEL_VERSION_HISTORY.md](MODEL_VERSION_HISTORY.md).

## 6. Clear skin (separate problem)

ACNE04 has no clear-skin class. Candidates found by search on 15 Dec 2026 (**licences quoted from search listings
only; verify on each page before use, and check image-level consent**):

| Candidate | What the listing says | Problem |
|---|---|---|
| Roboflow Universe "Face Skin Diseases" sets | CC BY 4.0, 498 images, classes acne / panu / rosacea / eksim / herpes | No healthy class; several listings look like copies of one set; image consent unknown |
| Kaggle "Facial Skin Diseases Dataset" (osmankagankurnaz) | Apache 2.0, acne class only | No healthy class |
| Kaggle "Facial Skin (Acne, Pigmentation, Pores, Wrinkles)" | Apache 2.0 | Different labels, no severity |
| Google SCIN (Hugging Face) | Own "SCIN Data Use License" | Self-reported conditions, not face-focused; read the licence |
| FFHQ-type face photos | Licences vary per image | Not labelled for skin condition; cannot be assumed clear |

No suitable ready dataset with labelled clear skin **and** matching acne photos was found. A model trained with
clear photos from one source and acne photos from another would learn the source, not acne. Safest option:
consented photos collected with the same camera setup for both groups. Until then the app keeps: self-reported
"none" wins; the experimental spot check withholds the grade; clear skin is never labelled mild; the user can
reject the AI suggestion; severity-dependent advice waits for the user to accept it.
