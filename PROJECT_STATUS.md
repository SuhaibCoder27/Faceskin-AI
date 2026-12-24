# FaceSkin AI - project status

Last updated: 23 December 2026 (E7 run and rejected)

## Redesign branch (`redesign/ui-ux`, not merged)

* Complete front-end redesign: new design system (`static/css/fs.css`), Bootstrap removed, new templates, 5-step questionnaire, real upload status, restyled PDF. No model, rule or backend logic changed.
* See `documentation/REDESIGN_REPORT.md`, `DESIGN_SYSTEM.md`, `VISUAL_ASSETS.md` and `documentation/redesign/`. Waiting for the owner's visual approval before any merge or push to `main`.

## Latest session (23 December 2026, E7 verified, final model decision)

* `acne_e7_experiments.zip` verified (SHA-256 `8d1a35ae...8441`). 9 runs, validation only, weights as intended (E6 none, E7 ordinal sample weights); E0 and E6 reproduced the earlier records exactly.
* **E7 fails the pre-set decision rule (3 of 5)**: severe recall 70.0 % (pass), but macro recall, kappa margin and overgrading by two or more grades fail. It recovered severe recall but lost most of E6's accuracy and calibration gains.
* **Decision: keep V1 as the default; V2 candidate unchanged and experimental; no E7 model; no more training experiments.** All numbers are validation results, not independent accuracy.
* Tests: **325 passed** in one run (321 + 4 new decision tests); nothing in the application changed.

## Latest session (23 December 2026, E7 preparation, safety review, dataset sources)

| Task | State |
|---|---|
| Dataset sources | Mendeley and AcneSCU pages read, nothing downloaded. **Neither fits** (Mendeley: three levels, counts/size/method not stated; AcneSCU: no severity grade, access by email, non-commercial). See [ACNE_INDEPENDENT_DATASET_OPTIONS.md](documentation/ACNE_INDEPENDENT_DATASET_OPTIONS.md) |
| E7 weighted ordinal | **Implemented and tested, not run.** Notebook `FaceSkin_Acne_E7_Weighted_Ordinal.ipynb` and new `faceskin_colab.zip` in `C:\Users\suhai\FaceSkin_Colab_Upload`. Steps in [ACNE_E7_EXPERIMENT.md](documentation/ACNE_E7_EXPERIMENT.md). No E7 result exists |
| Why E6 had no weights | Keras `class_weight` cannot take three targets per photo; the code skipped it. Candidate metadata corrected; original records kept |
| Safety | Severe photo suggestion now points to a dermatologist before it is accepted; "getting worse quickly" added to the see-a-doctor list; generic tips no longer name buttermilk or eggs (found by a persona check with a dairy allergy and a vegetarian) |
| PDF | Rendered and read page by page (7 pages). One orphaned heading ("Stress management") fixed |
| Automated tests | **321 passed** in one run (307 + 14 new) |
| Not done | Real browser session (extension not connected); live upload of a real face (only a 90 px fixture exists, correctly rejected as blurry by the app); no model was trained |

## Latest session (22 December 2026, experiment verification and testing guide)

* `acne_v2_experiments` ZIP verified (integrity, 12 runs, summary identical). Every Colab figure confirmed; E3 macro-F1 is 61.7 %. E6 beat E0 on every seed for accuracy and kappa, but **severe recall fell 70.0 % to 56.7 %** (likely because the ordinal run used no class weights). Details in [MODEL_EVALUATION.md](documentation/MODEL_EVALUATION.md). Nothing retrained.
* App started at http://127.0.0.1:5000 with V1 as the default; V2 stays off unless `FACESKIN_EXPERIMENTAL_ACNE_V2=1`.
* [MANUAL_TESTING_GUIDE.md](documentation/MANUAL_TESTING_GUIDE.md) and [ACNE_INDEPENDENT_DATASET_OPTIONS.md](documentation/ACNE_INDEPENDENT_DATASET_OPTIONS.md) added. **No suitable external dataset was verified; nothing downloaded.**

## Earlier session (22 December 2026, Acne V2 candidate verification)

| Task | State |
|---|---|
| Downloads | `acne_v2_candidate-20261222T052437Z-1-001.zip` found, integrity test passed, extracted, original kept. **`acne_v2_experiments` ZIP was not in Downloads: per-experiment results are unverified** |
| Candidate files | Stored separately in `models/experimental/acne_v2_candidate/`; hashes in `MANIFEST.json`. V1 and the archive untouched |
| Local check | Loads (TF 2.22 / Keras 3.16, safe mode). Validation metrics **reproduce Colab exactly** (68.1 % accuracy, kappa 0.802, severe recall 60.0 %). `scripts/verify_acne_v2.py` |
| V1 vs V2 (validation, 163 photos) | V2 better on accuracy (68.1 vs 62.0 %) and kappa (0.802 vs 0.733); **worse on severe recall (60 vs 75 %, 20 photos)** |
| Status of V2 | **Experimental, validation only. V1 stays the default.** Needs the independent test in [ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md](documentation/ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md) (not done; no photos collected, nothing downloaded) |
| Experimental mode | `FACESKIN_EXPERIMENTAL_ACNE_V2=1` shows a labelled side panel only; never used for advice, no accuracy shown. Off by default |
| Automated tests | **307 passed** in one run (293 + 14 new in `tests/test_acne_v2_candidate.py`) |
| Weights in git | V2 weights are **not** committed (ACNE04 academic-use only); restore steps in [MODEL_VERSION_HISTORY.md](documentation/MODEL_VERSION_HISTORY.md) |

Reminder of what each number means: validation accuracy (V2 68.1 %), independent test accuracy (none for V2; V1 57.0 % on ACNE04 test),
software tests (307 passed), real-world performance (not measured for either model).

## Latest session (21 December 2026, review, visual testing, accuracy plan)

* Visual check done with headless Chrome (desktop, 500 px mobile, dark, light, Tamil) and the PDF rendered page by page. Fixed: orphaned PDF heading, duplicated serum label, model metrics moved out of the main Results view, home page text, under-eye bands on Results.
* [ACCURACY_IMPROVEMENT_PLAN.md](documentation/ACCURACY_IMPROVEMENT_PLAN.md): dataset and model research, **awaiting your approval**. Nothing downloaded or trained.
* Tests: **255 passed**.
* GitHub push was rejected (git is signed in as another account); see the final report.

## Latest session (21 December 2026, wellness plan layer)

| Task | State |
|---|---|
| Audit against the new brief | **Done**: [FEATURE_AUDIT.md](documentation/FEATURE_AUDIT.md). GitHub backup verified complete first |
| Short questionnaire (`/questions`) | **Added.** Skin type from two questions, labelled self-reported |
| Product engine, routines, face packs, timetable, weekly planner (`/my-plan`) | **Added** (data in `data/products.json`, `facepacks.json`, `exercise_details.json`) |
| Under-eye region | **Added**, measured only, never labelled "dark circles" |
| PDF | **Extended** with the new sections |
| Models | **Unchanged.** Acne 57.0 %, skin type 41.7 % / 39.7 %. Not retrained: needs better data and your approval |
| Automated tests | **252 passed** (223 original, untouched, plus 29 new) |
| Not verified | Visual check in a browser (extension not connected), PDF page layout by eye, real phone/webcam, expert review |

## Latest session (16 December 2026, model integration)

| Task | State |
|---|---|
| Skin type model V1 | **Installed, not reliable.** Test 41.7 % (39.7 % re-scored here) against 41.0 % for guessing "normal"; validation below chance; always shown as uncertain |
| Acne model V1 | Unchanged: 57.0 % |
| Re-scoring | 5 of 156 predictions differ from Colab, all near-ties on face-cropped photos (OpenCV difference likely) |
| Integration | Done. Advice uses the person's own skin type |
| Automated tests | **223 passed** (218 plus 5 new) |
| Browser checks | Headless, simulated phone size and camera; one Tamil layout defect fixed |
| Application | Restarted on http://127.0.0.1:5000 with both models |

### Open items

1. Decide whether to keep showing the skin type result at all (it carries no useful information), or
   collect better labelled data.
2. Real webcam and phone testing.
3. Dermatologist and dietitian review (none has happened).
4. Acne V2 experiments (not run).

Details: [MODEL_EVALUATION.md](documentation/MODEL_EVALUATION.md),
[REAL_WORLD_TESTING.md](documentation/REAL_WORLD_TESTING.md).

## Earlier session (16 December 2026, dataset)

| Task | State |
|---|---|
| Skin type dataset | **Inspected.** 3,152 files are altered versions of about 1,127 photos; uploader's split leaks; labels noisy |
| Cleaning and split | **Done.** 1,037 photos: 725 train / 156 validation / 156 test; no source photo in two splits |
| Upload folder | **Ready:** `skin_type.zip`, `faceskin_colab.zip`, skin type notebook |
| Notebook data cells | Run here on the real zip; counts match. **Not trained, not run on Colab** |
| Acne V1 | Unchanged; no V2 experiments |

Details: [SKIN_TYPE_DATASET.md](documentation/SKIN_TYPE_DATASET.md). Next: section B of
[COLAB_GUIDE.md](documentation/COLAB_GUIDE.md).

## Earlier session (16 December 2026, preparation; blocker since resolved)

**Blocker: the skin type dataset is not on this computer.** `%USERPROFILE%\FaceSkin_Skin_Dataset\` does
not exist and no copy was found under the user folder. Not done, for that reason: inspection, cleaning,
real counts, `skin_type.zip`, training, evaluation.

| Task | State |
|---|---|
| Inspection and cleaning script | **Ready.** Excluded-files CSV, markdown report, sample sheets, mirrored-copy check, leak-free split, `skin_type.zip`. Tested on random noise only |
| Skin type notebook | **Updated.** Fixed: progress was not saved to Drive, so a disconnect lost it. Uses `skin_type.zip`, checks split counts, shows calibration. Dry run passed here; not run on Colab |
| App integration | **Ready.** A skin type result is used only after the person accepts it; reject and self-report work; measured results appear only for the installed model. No model, so the app shows "not available" |
| Upload folder | `faceskin_colab.zip` and the skin type notebook rebuilt; `skin_type.zip` missing |
| Acne V1 and V2 | Unchanged; no V2 experiments |

One existing test (`test_report_contains_model_results`) now accepts the skin type suggestion before
checking that the routine uses it.

Next: put the unzipped download in place, run the two commands in
[SKIN_TYPE_DATASET.md](documentation/SKIN_TYPE_DATASET.md), then follow section B of
[COLAB_GUIDE.md](documentation/COLAB_GUIDE.md).

## Earlier session (15 December 2026)

| Task | State |
|---|---|
| Independent re-scoring of the acne model | **Done.** 284/284 predictions and every metric identical to Colab; confusion matrix identical. Classifier only. [MODEL_EVALUATION.md](documentation/MODEL_EVALUATION.md) |
| Acne Model V1 preserved | **Done.** `models/archive/acne_v1/` with SHA-256 manifest; version name shown in the app and PDF; [MODEL_VERSION_HISTORY.md](documentation/MODEL_VERSION_HISTORY.md) |
| Why 57 % and what to try | **Done (analysis).** [ACNE_MODEL_IMPROVEMENT.md](documentation/ACNE_MODEL_IMPROVEMENT.md) |
| Acne V2 experiments | **Prepared, not run.** `training/FaceSkin_Acne_V2_Training.ipynb` + `training/acne_v2.py`; validation-only; no results exist |
| Clear-skin handling | Research documented; no suitable dataset found. App now requires the user to accept the AI acne grade before it changes advice; reject/override possible |
| Skin type dataset | Link given; **not downloaded** (needs your Kaggle login). Inspection script and Colab steps ready |
| Skin type training | **Not run.** Notebook reviewed and fixed; bundle rebuilt in `%USERPROFILE%\FaceSkin_Colab_Upload` |
| Face analysis testing | Simulated scenarios on one licensed photo; "face too small" explained and message improved; **no thresholds weakened** ([REAL_WORLD_TESTING.md](documentation/REAL_WORLD_TESTING.md)) |
| Expert review sheets | Written; **no expert has reviewed anything** ([EXPERT_VALIDATION.md](documentation/EXPERT_VALIDATION.md)) |
| Browser walkthrough | Done on a test copy (port 5001). **Mobile and real webcam not verified** |

Automated tests: **202 passed** (the original 178 plus 24 new), run at the end of this session.

**Restart the app** (`run.bat`): the copy already running on port 5000 started before these code changes.

## Earlier status (Phase 3)

## Environment

Windows 11 Home, Python 3.11.9, 16 GB RAM, Intel graphics (no NVIDIA GPU).
Virtual environment: `%USERPROFILE%\faceskin-venv`. Windows long paths are disabled.

## Original build

| Part | Status |
|---|---|
| Flask app, pages, dashboard, PDF | Done |
| Face detection, webcam, upload, quality checks, regions, features | Done |
| Skincare, exercise, lifestyle rules | Done; expert review pending |
| Diet engine (84 foods) | Done; GL unavailable |

## Phase 2: real AI models (software)

| Task | Status |
|---|---|
| Dataset research | Done |
| Dataset checking and splitting scripts | Done |
| Two Colab notebooks | Done |
| Model loading checks, calibrated confidence, uncertainty | Done |
| Predictions used by skincare, diet and PDF | Done (code); no model to feed it yet |
| Reliability warnings and robustness script | Done; thresholds not validated |
| Glycaemic load mechanism | Done; no permitted GI data, so nothing is shown |

## Phase 3: data, training preparation (15 December 2026)

### Downloaded datasets

| Dataset | State |
|---|---|
| **ACNE04** `Classification.tar` (official authors' source, academic use) | **Downloaded, extracted to `datasets/acne/`, verified.** 1,457 images, 0 damaged, 1,388 usable after removing duplicates and label conflicts. Counts and limits: [ACNE04_DATASET.md](documentation/ACNE04_DATASET.md) |
| Skin type (Kaggle, shakyadissanayake) | **Not downloaded.** Metadata checked; labels undocumented; waiting for your approval. [SKIN_TYPE_DATASET.md](documentation/SKIN_TYPE_DATASET.md) |
| Food (INDB, USDA SR Legacy) | Downloaded earlier |

### Trained models

| Model | State |
|---|---|
| **Acne severity** (EfficientNetB0, ACNE04, trained on Colab) | **Trained, exported to `models/acne/`, integrated in the app.** |
| Skin type | **Not trained.** Dataset not downloaded. |

### Actual evaluation results

**Acne severity, 284 held-out ACNE04 test images** (full tables, confusion matrix and overfitting
analysis in [MODEL_EVALUATION.md](documentation/MODEL_EVALUATION.md)):

| Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|
| 57.0 % | 56.1 % | 59.7 % | 56.3 % |

Per-class F1: mild 0.70, moderate 0.53, severe 0.34, very severe 0.68. 94 % of grades are
within one level of the true grade. Shown as "certain" for 46.5 % of images, right 66.7 % of
those. Moderate overfitting (train 74.7 % vs validation 61.3 %). **This is a weak model:** it
is only a rough guide, is untested on selfies or clear skin, and was split by image, not person.
It was independently re-run through the app's own loader (see Verification below).

### Acne model integration

- `models/acne/` holds `model.keras`, `metadata.json`, `class_labels.json`, `preprocessing.json`.
  Classes `mild, moderate, severe, very_severe`; the app's preprocessing is identical to the saved one.
- Uncertainty (threshold 0.6, temperature 1.1), self-reported options (a self-reported "none"
  always wins; an uncertain result falls back to the person's answer) and the experimental
  clear-skin check are all unchanged and still active.
- Valid grades feed skincare and diet. The dashboard and results page show the grade, the spot
  check count labelled "Experimental" and the measured accuracy; the PDF shows the same.
  Numbers are read from `evaluation/acne/test_metrics.json` (`modules/model_performance.py`).

### Completed software in this phase

- ACNE04 downloaded and validated; real class counts, duplicate and label-consistency checks.
- Training can **resume** after a Colab disconnect (progress saved on Drive per epoch);
  saved progress is ignored if data or settings changed.
- Trained models now export `preprocessing.json`; the app refuses a model whose saved
  preprocessing differs from its own.
- Evaluation now also saves every test prediction (CSV) and a sheet of misclassified images.
- Acne notebook updated for the real archive layout and Drive-based saving; Colab upload folder
  built at `%USERPROFILE%\FaceSkin_Colab_Upload`.

### Pre-training audit ([TRAINING_AUDIT.md](documentation/TRAINING_AUDIT.md))

- The 69 excluded images are fully accounted for (30 + 16 + 23); no leakage by name, bytes or
  duplicate group between splits; class weights use training images only; the test set is
  not used for any choice; resume tested with a simulated disconnect.
- **New safeguard:** the acne grade is shown only if a separate non-neural spot check also finds
  acne-like spots; a self-reported "none" overrides the model. Thresholds are unvalidated.
- One existing test (`test_report_contains_model_results`) was edited: its stand-in grade now
  needs the spot check to report spots, because the portrait it uses has no acne.
- Skin type Kaggle set: licence and size checked on the Kaggle page; not downloaded (needs your login).

### Not started (blocked on a trained model or on approval)

| Task | Blocker |
|---|---|
| Skin type model integration | Needs a trained skin type model |
| Acne model on selfies / webcam / clear skin / varied skin tones | Not evaluated; needs labelled photos of that kind |
| Skin type dataset download and training | Needs your Kaggle account and your approval |
| Recommendation UI changes, dermatologist/dietitian review sheet (Task 7) | Not started |
| Browser, webcam, mobile, dark-mode testing (Task 8) | Not repeated in this session; the automated suite was run |

## Test results

- `pytest tests`: see the final line of the latest run in the session report (157 passed before the audit changes; 8 tests added since).
- The resume test uses random noise and an untrained network. It tests code, not accuracy.
- Browser run of the original build (headless Edge) passed; it has not been repeated.

## Facial analysis improvements (latest)

- Skin masking (`modules/skin_mask.py`): hair, brows, eyes, lips, teeth and background are excluded; regions with too
  little skin are shown as "Not measured". Evidence and limits: `documentation/OPENCV_SKIN_MASKING.md`.
- Acne V2 is prepared (staged validation-only notebook, one-shot final paired test) but NOT run:
  `documentation/ACNE_V2_COLAB_INSTRUCTIONS.md`. V1 is unchanged.
- Derm Foundation reviewed (read only): `documentation/DERM_FOUNDATION_REVIEW.md`. Not downloaded or accepted.
- Timetable now keeps exercise away from meals and tells the user when it had to move a session.
- Personalisation, allergy, diet, fitness and timetable behaviour covered by `tests/test_personalisation.py`.
- Browser tested through real headless Chrome with viewport emulation (360, 390, 430, 768, 1280; light, dark, Tamil).
  Tamil covers only about 4 to 26 % of visible text (menus, headings); the questionnaire, plan and PDF are English.

## Known issues and limits

- No skin type model. The acne model (V1) is weak (57 %).
- ACNE04 has no patient IDs (test results will likely be optimistic), no clear-skin class,
  side-view photos, and mixed photo sources by class. Details in ACNE04_DATASET.md.
- The acne notebook was run on Colab; the V2 and skin type notebooks have not been.
- The webcam has been tested only with a simulated camera.
- Quality and warning thresholds are not tuned on many photos, skin tones or lighting.
- A covered region gives a warning, not a rejection, and the warning can miss cases or
  fire on beards and coloured light.
- Redness and brightness change a lot with lighting.
- The shine measure is near zero on evenly lit photos.
- ACNE04 is made of side-view close-ups, unlike the app's front photos.
- Allergen tags come from keyword rules; review `data/food_data.csv`.
- Rules are pending expert validation.
- Tamil covers menus, headings and main buttons only; the PDF is English.
- Results are stored in one server process; not a production deployment.
- INDB repository has no licence file.
- The optional FAQ assistant is not built.

## Next steps

1. Run the acne notebook on Colab (`documentation/COLAB_GUIDE.md`), download `acne_results.zip`
   and unzip it in the project folder.
2. Then: integration checks, dashboard/PDF display, evaluation write-up with the real numbers.
3. Decide on the skin type dataset (see `documentation/SKIN_TYPE_DATASET.md`).
4. Test with consented front-facing photos of different skin tones and lighting.
5. Ask a dermatologist and a dietitian to review the rules.
