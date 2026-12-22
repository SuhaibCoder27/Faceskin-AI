# Experiment E7: weighted ordinal severity (prepared 23 December 2026, **not yet run**)

**Question:** E6 (ordinal) raised accuracy and kappa but lowered severe recall (70.0 % to 56.7 %). Was that because E6 trained without class weights? E7 is E6 with class weights and nothing else changed.
No result exists yet. Everything below is the preparation; numbers will only be written after you run it and send the results back.

## Why E6 had no class weights

`training/acne_v2.py` sets `class_weight=None` for the ordinal model. Keras's `class_weight=` argument needs **one integer label per photo**, and the ordinal model is trained on
**three 0/1 targets per photo** ("is the grade above mild / moderate / severe?"). So the weights were skipped, silently, while the saved settings still said `class_weight: true`.
E6 therefore behaved like E5 (also unweighted, also low severe recall: 53.3 %).

## What E7 does

* Same weights as E0: `n / (4 * n_c)` from the **training** labels only (the code `class_weights()`).
* One weight per training photo is passed to `fit(sample_weight=...)` (`ordinal_sample_weights()`). The photo's loss (the mean of its three binary cross-entropies) is multiplied by its grade's weight.
  This is the class-weighted expected loss E0 minimises: every grade carries the same total weight (n/4), and the mean weight is 1, so the learning rate keeps its scale.
* Validation data stays **unweighted**, so early stopping and the reported numbers are comparable with E0 and E6.
* Everything else is identical to E6: EfficientNetB0, ordinal head, dropout 0.3, learning rates, epochs, standard augmentation, same split, seeds 7, 42, 123.
* The earlier `E7_resnet50` idea (never run) was renamed `E10_resnet50` so the name E7 is unambiguous.

**Checked by tests (`tests/test_acne_v2.py`, tiny random runs):** weights balance the grades and average 1; E7 differs from E6 only by `ordinal_weighted`; the sample weights really reach `fit()` (four distinct values) for E7 and are absent for E6;
the two runs give different outputs; the old E0 to E6 records still match the code. These show the weighting is wired in, not that it improves anything.

## Metadata correction

* New code: `weighting_applied(cfg)` records what really weighted the loss (`none`, `class_weight`, `focal_alpha` or `ordinal_sample_weights`); every new run file stores it, and `effective_settings()` is what the notebook now writes into an exported `metadata.json`.
* The candidate in `models/experimental/acne_v2_candidate/metadata.json` now says `settings.class_weight: false` with a `metadata_corrections` entry giving the original value (true) and the reason. The model file is unchanged. Its hash list was updated (`metadata.json` original SHA-256 `5094b8dc…` is kept in `MANIFEST.json`).
* The original records are **preserved untouched**: the 12 run files in `evaluation/acne_v2/experiments/`, the Colab ZIP in Downloads, and the Drive copy of the candidate still show the old flag.

## What is measured (validation only, never the 284 test photos)

Per run (`detailed` in each JSON): accuracy, macro precision / recall / F1, quadratic kappa, per-class recall and precision, severe and very-severe recall, severe-or-above recall, within-one-grade,
confusion matrix, undergrading and overgrading rates (and by two or more grades), mean absolute grade error, and calibration (NLL, Brier, expected calibration error, confidence share, accuracy when confident, before and after the fitted temperature).
The validation probabilities are saved too, so any other measure can be computed later without retraining.

**Decision rule, fixed before running:** E7 is worth carrying forward only if, over the three seeds, against E6: severe recall **and** macro recall are higher; kappa is not lower by more than 0.02; overgrading by two or more grades does not rise;
and severe recall is not below E0's mean minus its standard deviation. Otherwise E6 or V1 stays. Even then V2 stays experimental until an independent test.

## Exact steps (free T4 GPU, nothing trains on your PC)

1. In `C:\Users\suhai\FaceSkin_Colab_Upload` (already prepared) are `faceskin_colab.zip` (rebuilt, includes E7) and `FaceSkin_Acne_E7_Weighted_Ordinal.ipynb`.
   If you change code later, rebuild with `python scripts/make_colab_bundle.py --stage C:\Users\suhai\FaceSkin_Colab_Upload`.
2. Open Google Drive, folder `FaceSkin`. **Replace** the old `faceskin_colab.zip` with the new one (same name) and upload `FaceSkin_Acne_E7_Weighted_Ordinal.ipynb`. `Classification.tar` must already be there. Do not touch `acne_v2_candidate` or `acne_v2_experiments`.
3. Double-click the notebook in Drive, open with Google Colab. **Runtime > Change runtime type > T4 GPU > Save.**
4. **Runtime > Run all.** Allow Drive access when asked (the first code cell that mounts Drive). Wait; expect about 1 to 1.5 hours (9 runs). If the session disconnects, reconnect and run all again: finished runs are saved in Drive `FaceSkin/acne_e7_experiments/` and skipped.
5. Check section 4 printed `E6 ... weighting actually applied: none` and `E7 ... ordinal_sample_weights`, and a mean sample weight of 1.0. If an assertion fails, stop and tell me.
6. Section 6 prints the comparison. Section 7 downloads `acne_e7_experiments.zip`. (Do not export any model.)
7. Put that ZIP in your Downloads folder and tell me. I will verify its integrity, recompute the tables, apply the decision rule above and update the documentation.

Notes: E0 and E6 are re-run (their old files did not store per-class results), and a GPU may not reproduce the earlier E0/E6 numbers exactly; compare E7 with the E0/E6 of this session. The ACNE04 test photos load into memory with the data but are never used. Free Colab can disconnect; that only costs time.

## Outcome (23 December 2026): E7 failed the decision rule

Run on Colab and verified locally; see [MODEL_EVALUATION.md](MODEL_EVALUATION.md). Fails conditions 2 (macro recall 0.6738 against E6's 0.6804), 3 (kappa 0.7732 against the 0.7795 floor) and 4 (overgrading by two or more grades 1.4 % against 0 %);
passes 1 (severe recall 70.0 % against 56.7 %) and 5. The weighted model is not exported. No further experiments are planned unless you decide otherwise.
