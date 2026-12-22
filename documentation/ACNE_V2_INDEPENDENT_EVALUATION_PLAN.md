# Acne V2: independent evaluation plan

Written 22 December 2026. **Nothing in this plan has been done.** No photos were collected and no dataset was downloaded.

## Why it is needed

V2 was chosen using the 163 ACNE04 **validation** photos only. Validation numbers are optimistic for the model that was picked
because it was picked for them. The 284 ACNE04 **test** photos were already used to report V1 (57.0 %). The V2 final-test notebook
([FaceSkin_Acne_V2_FinalTest.ipynb](../training/FaceSkin_Acne_V2_FinalTest.ipynb)) would score V2 on those same 284 photos. **Do not run it to approve V2:**

* It is a legitimate "V2 against V1 on ACNE04" comparison (V2 was never tuned on those photos), but ACNE04 has no patient IDs, so both models'
  numbers are probably optimistic, and the photos are close-ups from the side, not front selfies.
* It can only be run once (it refuses to overwrite its result file); using it as the approval step would spend the last untouched
  ACNE04 test data without answering the question that matters (do selfies get the right grade?).
* What it needs if you ever run it for the record: `faceskin_colab.zip`, `Classification.tar`, and the candidate folder in Google Drive
  `FaceSkin/`, a GPU is not required, `CONFIRM_RUN_ONCE = True`. Its rule is fixed in advance: V2 replaces V1 only if the 95 % intervals of the accuracy
  difference and of the kappa difference are both above zero.

## The simplest plan that answers the real question

**Question:** on front-facing phone photos like the ones people upload, does V2 grade acne better than V1, especially severe acne?

1. **Photos (consented, private).** Ask volunteers (friends, classmates) for a front-facing photo taken the way a user would take it
   (phone, daylight, no filter). Written consent that says what the photo is used for, that it stays on your PC, and that it can be deleted on request.
   Keep them in `datasets/acne_selfies/` (already git-ignored under `datasets/**`). **Never commit or upload them.**
2. **Labels (the hard part).** The grade must come from someone other than the model:
   * best: a dermatologist grading the photo with the same four-level lesion-count scale ACNE04 uses (Hayashi), or
   * acceptable for a student project: two people count visible lesions independently, using the scale, and disagreements are settled by a third. Say clearly in the report that these are not clinical labels.
   Record who graded, how, and how often they disagreed.
3. **Clear skin.** Include clear-skin photos, but keep them **out of the four-grade scores**. Neither V1 nor V2 has a "none" class; the spot check
   ([clear_skin_check.py](../modules/clear_skin_check.py)) is what handles clear skin. Report that check separately: what share of clear photos are correctly withheld.
4. **Run through the real app path** (`pipeline.analyse`, face crop, spot-check gate) with both models side by side, then score. Also score the model alone to separate "model wrong" from "gate withheld".
5. **Decide in advance (write it down before looking at results):** V2 replaces V1 only if, on the new photos, **all** of these hold:
   * overall accuracy and quadratic kappa are higher, with the paired bootstrap 95 % interval of the difference above zero;
   * **severe + very-severe recall is not lower than V1's** (V1 is the stricter reference; see below);
   * V2 does not produce more confident wrong answers (check the share of wrong predictions at confidence of 60 % or more).
   Otherwise V1 stays. A tie keeps V1.

## How many photos

The width of the uncertainty is the limit, not the model. 95 % (Wilson) intervals for a recall of 60 % to 80 %:

| Severe photos | Recall seen | 95 % interval |
|---:|---:|---|
| 20 (ACNE04 validation) | 12 / 20 = 60 % | 39 % to 78 % |
| 30 | 21 / 30 = 70 % | 52 % to 83 % |
| 60 | 42 / 60 = 70 % | 57 % to 80 % |

So the validation severe recall of both models (V1 75 %, V2 60 %, 20 photos) **cannot separate them**. Realistic target: at least 30 photos per
grade (about 120 graded photos) plus 30 clear-skin photos. Severe and very severe acne is uncommon among volunteers; if too few can be found,
say that the severe result is inconclusive instead of reporting a percentage.

## Alternative: an external dataset

Only if volunteers cannot supply enough severe cases, and **only after you approve it**: a published acne-grading dataset with
a written licence that allows this use, front or three-quarter views, and grades from clinicians. None is chosen or downloaded.
Shortlist and licence status belong in [DATASET_RESEARCH.md](DATASET_RESEARCH.md); a Kaggle uploader's licence claim does not give the photographed
people's consent. Check overlap with ACNE04 before use.

## What V2 already shows (validation only)

| | V1 | V2 | Note |
|---|---:|---:|---|
| Accuracy | 62.0 % | 68.1 % | 163 photos |
| Quadratic kappa | 0.733 | 0.802 | grades are ordered, so near-misses matter |
| Severe recall (grade "severe" only) | **75.0 %** (15/20) | 60.0 % (12/20) | V2 is lower; 5 of the 8 missed go to very severe |
| Severe or very severe, caught as either | 91.7 % | 88.9 % | |
| Very severe recall | 81.3 % | 81.3 % | 16 photos |
| Confident predictions (60 % or more) | 49 % | 74 % | V2 abstains less |

V2's severe recall is the one number that must not get worse. Most of its severe misses land on very severe, which would still send a person to
the severe or very-severe advice, but this is 20 photos and is not proof.

## What the evaluation does not replace

Dermatologist review of the advice, testing with different skin tones, lighting, glasses and webcams, and the generic limits in
[REAL_WORLD_TESTING.md](REAL_WORLD_TESTING.md).
