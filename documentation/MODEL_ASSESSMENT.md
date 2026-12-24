# AI model and recommender-training assessment

No model was trained, retrained, replaced or downloaded for this work, and the held-out ACNE04 test set was not touched.

## 1. Reported accuracies, checked against the artifacts in this repository

| Model | Claimed | Recorded in `models/<name>/metadata.json` | Also in `documentation/MODEL_VERSION_HISTORY.md` | Verdict |
|---|---|---|---|---|
| Acne V1 (4 grades) | 57.0 % | test accuracy **0.5704** (57.04 %), macro-F1 0.5628 | 57.0 %, independently re-scored on 15 Dec 2026 with identical numbers | **Confirmed.** 284 held-out ACNE04 photos. |
| Skin type V1 (dry / normal / oily) | 41.7 % | test accuracy **0.4167**, macro-F1 0.4137 | 41.7 % against a **majority-class guess of 41.0 %** | **Confirmed, and not reliable:** it is barely above guessing, and it has no "combination" class. |

How the app already treats them (unchanged, and kept):
* Both results are labelled *experimental* and set `needs_confirmation`. They are **never** used for advice until the person accepts them (`skincare.resolve_condition`). Otherwise the person's own questionnaire answers are used.
* The acne model has no "clear skin" class, so a grade is only shown if a separate, non-neural spot check also finds acne-like spots.
* The V2 candidate stays in `models/experimental/`. It is off by default and has only validation numbers, no independent test, so it was **not** promoted and V1 was **not** overwritten (V1 is hash-protected by `tests/test_model_versions.py`).

## 2. Would a trained recommendation model help?

**Not with the data that exists, so none was built.**

* A recommender learns from *outcomes*: for people like X, did plan Y help. This project has no such data: no consented users with before/after skin outcomes, no dermatologist-labelled "right plan" for any profile.
* The only labelled data (ACNE04, a Kaggle skin-type set) are photographs with labels. They can train an image classifier but say nothing about which routine, meal or exercise suits a person.
* Synthetic profiles can test software (they do: `tests/test_recommendation_engine.py`). If a model were trained on synthetic profiles it would only learn the rules that generated them, and any accuracy figure would be circular. **No such model was trained and no accuracy is claimed.**
* The current hybrid rule engine is auditable, deterministic, and every output can be explained (`modules/explain.py`). A learned model would be harder to explain and could not be shown to be safer.

**Decision:** keep the explainable hybrid rule engine. Revisit only if real, consented, outcome-labelled data becomes available.

## 3. If additional training is ever justified (preparation only, nothing started)

**Data required**
* Consented participants (ethics approval for the institution; GDPR/DPDP-style consent; right to delete).
* For each participant: questionnaire answers (same fields as the app), a dermatologist-graded baseline (skin type, acne grade), the plan that was *actually followed*, weekly adherence, and a graded outcome after 8-12 weeks. Skin tone and age spread must be recorded.
* At least a few hundred participants per outcome class; split **by person**, never by photo.

**Method**
* Baselines first: (a) the current rule engine, (b) "most common plan". A learned model must beat both on a held-out set of *different people*.
* Candidate: a small gradient-boosted or logistic model predicting adherence or improvement from the questionnaire, used only to *re-order* options that already passed the hard safety rules. It must never override a safety exclusion.
* Report per-skin-tone and per-age-group results, calibration, and confidence intervals.

**Acceptance criteria (all required)**
1. Beats both baselines on person-level held-out data with the lower bound of a 95 % interval above the baseline.
2. Zero safety-rule violations on a 10,000-profile stress set (the test in this repo is the starting point).
3. No subgroup (skin tone, age group, sex) more than 5 points below the overall result.
4. A clinician reviews 100 random plans and rates at least 95 % as acceptable.
5. Explanations remain available for every recommendation.

**Not allowed:** training on synthetic profiles and quoting the result as accuracy; downloading large datasets or starting paid training without approval.
A Colab notebook for such an experiment can be prepared later in `notebooks/` once data exists.

## 4. Remaining model limitations (shown to users in the app)
* Photo analysis is a measurement aid, not a diagnosis.
* Acne grade quality (57 %) is not good enough to act on without the person's confirmation.
* Skin type from a photo is not reliable (41.7 %); the questionnaire is the primary source.
* Dermatologist validation of the rules is still pending (`documentation/EXPERT_VALIDATION.md`).
