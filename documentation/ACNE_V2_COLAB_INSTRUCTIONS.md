# Acne Model V2: exact Colab steps (free T4 GPU, nothing trains on your PC)

V1 (57.0 % on 284 ACNE04 test photos) stays untouched. V2 only replaces it if the paired test below says so.

## Plan in one paragraph
Change one thing at a time against the V1 recipe (E0), choose using validation data only, repeat each with three
seeds so noise is visible, then spend the test set once. Experiments: E0 V1 recipe, E6 ordinal severity head,
E3 dropout plus label smoothing, E5 no class weights. Stage 2 repeats the best with `CROP = True` (face crop; the
detector found one face in about 81 % of ACNE04 photos, the rest stay uncropped). Calibration (temperature) is fitted
on validation. Guard tests stop the experiment notebook from touching the test set or `models/acne`.

## Steps
1. On your PC, the folder `C:\Users\suhai\FaceSkin_Colab_Upload` already holds `Classification.tar`,
   `faceskin_colab.zip` (rebuilt with this version), and the three notebooks.
2. Go to drive.google.com, make a folder `FaceSkin`, upload `Classification.tar` and `faceskin_colab.zip` into it.
3. Upload `FaceSkin_Acne_V2_Training.ipynb` and `FaceSkin_Acne_V2_FinalTest.ipynb` to Drive and open the first with
   Google Colab. Runtime, Change runtime type, **T4 GPU**. Free tier only.
4. In the Settings cell leave `STAGE = "stage1"`, `CROP = False`. Run all cells in order. Sign in to Drive when asked.
   Estimated about 5 minutes per run, about 1 hour for 4 experiments x 3 seeds (an estimate, not measured).
   If the session disconnects, reconnect and run again: finished runs are saved to Drive and skipped.
5. Read the validation table: accuracy, macro-F1, quadratic kappa, recall on severe grades. Differences smaller than
   the spread between seeds are noise. Do not look at test numbers (the notebook does not print any).
6. Optional stage 2: set `STAGE = "stage2"` and `CROP = True`, run again (results go to `acne_v2_experiments_crop`).
7. Section 7: set `CHOSEN` to ONE experiment name and run it. This saves `acne_v2_candidate` to Drive.
8. Open `FaceSkin_Acne_V2_FinalTest.ipynb`, set `CONFIRM_RUN_ONCE = True`, run all. It refuses to run twice. It tests
   the candidate and the V1 predictions on the same 284 test photos and prints McNemar p-value and paired bootstrap
   95 % intervals for accuracy, kappa and macro-F1 differences.
9. **Decision rule (fixed in advance):** V2 replaces V1 only if the lower end of the 95 % interval is above 0 for both
   accuracy and kappa. Otherwise keep V1 and say so.
10. Download `acne_v2_final_test.json` and the candidate folder from Drive and send them back. Nothing is copied
    into `models/acne` automatically.

## Honest caveat
ACNE04 has no patient IDs, so photos of the same person may sit in both training and test sets. All numbers,
including V1's, are probably optimistic. A V2 win would mean "better on ACNE04", not "better on selfies".

## Outcome (22 December 2026)

Stage 1 ran; E6_ordinal_severity (seed 42) was exported as a candidate and verified locally: see
[MODEL_VERSION_HISTORY.md](MODEL_VERSION_HISTORY.md) and [MODEL_EVALUATION.md](MODEL_EVALUATION.md). Stage 2 (face-cropped training) has not been run.
Do not run the final-test notebook to approve V2; see [ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md](ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md).
