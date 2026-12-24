# FaceSkin AI

**Analyse Your Skin. Personalize Your Wellness.**

AI-Powered Facial Skin Condition Analysis and Personalized Skincare and Diet Recommendation System
using OpenCV and Deep Learning. Version 1 is an academic research baseline.

- **Team:** Dhanush Kumar J, Mathesh T
- **Guide:** Mr. L.P. Narayanan
- **Department:** Information Technology, Dr. M.G.R. Educational and Research Institute

> **For academic research and awareness only. This is not a medical diagnosis or treatment, and it
> does not replace a dermatologist, doctor or dietitian.**

## Model results at a glance

| Model | Test accuracy | Macro F1 | Guessing the commonest class | Verdict |
|---|---|---|---|---|
| Acne severity V1 (EfficientNetB0), 284 ACNE04 photos | **57.0 %** | 56.3 % | 42.6 % | Weak; an AI suggestion the user must accept |
| Skin type V1 (MobileNetV2), 156 photos, Colab | **41.7 %** | 41.4 % | 41.0 % | **Experimental and unreliable** |
| Skin type V1, same photos re-scored on Windows | **39.7 %** | 39.2 % | 41.0 % | Below that guess |

The skin type model did not learn anything useful: every result is shown as "uncertain", and skincare
recommendations use the **person's own answer** for skin type. Details:
[MODEL_EVALUATION.md](documentation/MODEL_EVALUATION.md).

## Problem statement

General skincare and diet advice ignores a person's own skin, habits, allergies and diet preference.
Professional assessment is not always at hand. This project asks how far a face photo, simple image
measurements and clear rules can support everyday wellness awareness, and reports honestly where they
cannot.

## Objectives

1. Detect one face with OpenCV and check that the photo is usable.
2. Measure colour and texture in five facial regions.
3. Train and evaluate transfer-learning models for acne severity and skin type.
4. Give skincare, diet, exercise and lifestyle guidance from transparent rules.
5. Show the results in a web dashboard and a PDF report, with their limits.

## Features

| Feature | State |
|---|---|
| Photo upload and webcam capture | Working (webcam tested with a simulated camera only) |
| Face detection (OpenCV DNN, YuNet), landmarks, five regions | Working |
| Blur, brightness, single-face, head-turn and face-size checks | Working |
| Colour and texture measurements with charts | Working |
| Acne severity grade with an experimental clear-skin check | Working, weak |
| Skin type prediction | Installed, unreliable |
| Accept or reject an AI suggestion; self-reported answers | Working |
| Skincare, 7-day diet (287 foods), exercise, lifestyle, BMI | Working |
| Personalised diet and exercise from the questionnaire (region, favourites, dislikes, foods at home, cooking time, relative budget, preferred activities, home or outdoor) | Working |
| Accounts, saved plans, done / skipped / not-suitable marking, weekly feedback | Working |
| Day-7 e-mail reminders | Working; one real test e-mail received (see below) |
| PDF report (12 sections, saved plan and session) in English, Tamil, Hindi and Telugu | Working |
| Four languages (English, Tamil, Hindi, Telugu; machine-drafted, not native-reviewed), yellow / black / white theme, phone layout | Working |
| Soft scanning sound (about 12 % volume, can be turned off, remembered per browser) | Working |

## System architecture

```mermaid
flowchart TD
    A[Upload or webcam photo] --> B[Consent and file checks]
    B --> C[OpenCV face detection and quality checks]
    C --> D[MediaPipe landmarks and five regions]
    D --> E[Colour and texture measurements]
    C --> F[Aligned face crop]
    F --> G[Acne model and skin type model]
    D --> H[Experimental clear-skin check]
    H --> G
    E --> I[Flask results and dashboard]
    G --> I
    J[User's own answers] --> K[Rule engines: skincare, diet, exercise, lifestyle]
    G -->|only accepted, confident results| K
    K --> I
    I --> L[PDF report]
```

## Technology stack

| Layer | Tools |
|---|---|
| Web | Python 3.11, Flask, Jinja2, Bootstrap, Chart.js |
| Vision | OpenCV (contrib), MediaPipe Face Landmarker |
| Machine learning | TensorFlow / Keras, scikit-learn, Google Colab (GPU) |
| Data | CSV and SQLite (food table) |
| Reports and tests | ReportLab, pytest |

Exact versions are in [requirements.txt](requirements.txt).

## OpenCV facial analysis workflow

1. YuNet finds faces; exactly one is required.
2. Face width (at least 180 px) and head turn are checked.
3. Blur (variance of Laplacian) and brightness are checked.
4. The face is rotated so the eyes are level, cropped and resized to 512 px wide.
5. MediaPipe landmarks outline forehead, cheeks, nose and chin.
6. Redness, shine, texture (including LBP), roughness and brightness are measured per region.
7. Unreliable regions get a warning.

These are pixel measurements that change with lighting and camera. They are not clinical tests.

## AI model architecture

Both models use ImageNet transfer learning on a 224 x 224 face image: train a new head, then fine-tune
the last 30 layers. They use class weights, augmentation during training only, early stopping,
learning-rate reduction, checkpoint recovery and temperature calibration. A prediction below 60 %
confidence is shown as uncertain.

| | Acne severity | Skin type |
|---|---|---|
| Backbone | EfficientNetB0 | MobileNetV2 |
| Classes | mild, moderate, severe, very severe | dry, normal, oily |
| Model file | `models/acne/model.keras` | `models/skin_type/model.keras` |

The acne model has no clear-skin class, so its grade is shown only if a separate spot check also finds
acne-like spots.

## Dataset information

**The datasets are not in this repository.**

| Dataset | Used for | Terms | After cleaning |
|---|---|---|---|
| ACNE04 (official authors' release) | Acne severity | Academic use | 1,388 images: 941 / 163 / 284 |
| [Oily, Dry and Normal Skin Types](https://www.kaggle.com/datasets/shakyadissanayake/oily-dry-and-normal-skin-types-dataset) (Shakya Dissanayake, Kaggle) | Skin type | Apache 2.0 as claimed by the uploader; photo ownership and consent not documented | 1,037 photos: 725 / 156 / 156 |

Splits are train / validation / test. See [ACNE04_DATASET.md](documentation/ACNE04_DATASET.md) and
[SKIN_TYPE_DATASET.md](documentation/SKIN_TYPE_DATASET.md). Neither has person identifiers.

The trained weights are included for academic reproducibility. Rights to redistribute models trained
on these datasets have not been confirmed; do not use them commercially.

## Recommendations

All four are rule-based, readable files in [data/](data/), and **not yet reviewed by a professional**.

- **Skincare:** morning and evening routine from skin type, acne level, sensitivity and preferences,
  with advice on when to see a dermatologist.
- **Diet:** seven-day plan filtered by diet type, allergies and dislikes, with Indian and South Indian
  options. A confident or self-reported acne grade lists foods with less free sugar first. Glycaemic
  load is unavailable because no permitted source was found.
- **Exercise:** weekly plan from age, activity level, experience, time, goal and limitations. It never
  uses the photo.
- **Lifestyle:** guidance on sleep, water, stress and time outdoors.

## Installation (Windows)

1. Install Python 3.11 (64-bit) and Git.
2. `git clone https://github.com/SuhaibCoder27/Faceskin-AI.git`
3. In the folder, double-click `setup.bat` (needs internet, downloads about 1 GB of libraries).

The trained models and face detection models come with the clone. Git LFS is not needed.

Manual steps (any operating system):

```
python -m venv <short-path>/faceskin-venv
<venv python> -m pip install -r requirements.txt
<venv python> scripts/download_models.py
```

## Start the application

Double-click `run.bat` (or `<venv python> app.py`) and open <http://127.0.0.1:5000>. The first analysis
may wait about 15 seconds while MediaPipe loads. Optional settings are in `.env.example`. The login screen opens first; create an account and
verify it by e-mail.

### E-mail setup
Copy `.env.example` to `.env` (never commit `.env`). With `MAIL_MODE=preview` (default) e-mails are written to
`instance/mail_preview` and nothing is sent. For real e-mail set `MAIL_MODE=smtp` and `SMTP_HOST`, `SMTP_PORT`,
`SMTP_USERNAME`, `SMTP_PASSWORD` (for Gmail, an App Password), `MAIL_FROM`, and set `APP_BASE_URL` to the public
address, because e-mailed links use it. Steps: `documentation/GMAIL_SMTP_SETUP.md`.

### Reminder worker
Day-7 reminders are sent only while the worker runs: double-click `start_worker.bat` (or `<venv python> worker.py`)
and leave it open. Check the queue without sending anything: `python scripts/reminder_status.py`.
Send one marked test reminder: `flask --app app send-day7-test --to <address> --confirm`.
The real Day-7 test e-mail was **received successfully** by the project owner (2026-12-24). The mail server accepted
it and the owner confirmed it reached the inbox; delivery to other providers has not been tested. Audit:
`documentation/REMINDER_READINESS.md`.

## Google Colab training

The models are already trained. To repeat a run, follow [COLAB_GUIDE.md](documentation/COLAB_GUIDE.md):

1. Build the code bundle: `python scripts/make_colab_bundle.py`
2. Skin type: make `skin_type.zip` with `scripts/inspect_skin_type_dataset.py --export`. Acne: use the
   official `Classification.tar`.
3. Upload to a Google Drive folder named `FaceSkin`, open the notebook in [training/](training/),
   choose a GPU runtime and run all cells. Progress is saved to Drive.
4. Unzip the results into the project.

**The local training scripts write into `models/` by default and would overwrite the installed models.**

## Restoring and checking the models

A clone already contains them. SHA-256 hashes are in [models/MANIFEST.sha256](models/MANIFEST.sha256):

```
cd models
sha256sum -c MANIFEST.sha256        # Git Bash
```

Acne Model V1 is also frozen in `models/archive/acne_v1/`; to restore it, copy its `model.keras`,
`metadata.json`, `class_labels.json` and `preprocessing.json` into `models/acne/`. The archive has its
own `MANIFEST.json`, checked by the tests.

## Project folder structure

| Path | Contents |
|---|---|
| `app.py`, `config.py` | Flask routes and settings |
| `modules/` | OpenCV analysis, classifiers, recommendation engines, PDF |
| `templates/`, `static/` | Web pages, styles, scripts |
| `data/` | Rules, dish selection, food data, translations |
| `models/` | Trained models, V1 archive, face detection models |
| `training/` | Colab notebooks and training code |
| `scripts/` | Dataset preparation, checking and re-scoring tools |
| `evaluation/` | Measured results (no dataset face pictures) |
| `tests/` | Automated tests |
| `documentation/` | Guides, dataset research, evaluation, testing |

## Automated testing

```
%USERPROFILE%\faceskin-venv\Scripts\python.exe -m pytest tests -q
```

223 tests. They check software behaviour; they do not show real-world accuracy. They need no dataset download.

## Current limitations

- **Acne (57.0 %):** grades are often confused; trained on side-view close-ups from one dataset; cannot
  recognise clear skin; not tested on selfies or varied skin tones.
- **Skin type (41.7 % / 39.7 %):** practically guessing; inconsistent labels of unknown origin.
- Neither model is clinically validated. No dermatologist or dietitian has reviewed the rules.
- Not tested with a real webcam, a real phone or consented photos of real users.
- Lighting, make-up, glasses and masks can change or break results.
- Tamil, Hindi and Telugu text is machine-drafted and has not been reviewed by native speakers (`documentation/TRANSLATION_REVIEW.md`).
- Tamil Nadu dishes are under-represented (the sources have no pongal, kootu, ragi or kambu dishes; none were invented). Cost groups are relative labels, not prices. Allergen tags are rule-derived. No dietitian or trainer has reviewed the food or exercise rules.
- Scanning sound was tested in desktop Chrome only (no iPhone Safari, Firefox or Android).
- A single-process local application, not a production deployment.

## Future enhancements (not started)

- Consented, dermatologist-labelled photos with person identifiers.
- Acne Model V2 experiments ([plan](documentation/ACNE_MODEL_IMPROVEMENT.md)).
- A clear-skin class and testing across skin tones and lighting.
- Expert review of the rules; verified glycaemic index data.

## Data, components and licences

| Item | Source | Licence / note |
|---|---|---|
| YuNet face detector | OpenCV Zoo | MIT |
| Face Landmarker | Google MediaPipe | Apache 2.0 |
| Indian food data (232 prepared dishes in `data/food_data.csv`) | [Indian Nutrient Databank](https://github.com/lindsayjaacks/Indian-Nutrient-Databank-INDB-) (Current Developments in Nutrition, 2024, open access) | The repository has no licence file. Only a selected subset of nutrient values is included, with attribution; the raw file is not redistributed. Cite the paper and confirm terms before any wider reuse |
| Single foods (55 in `data/food_data.csv`) | USDA FoodData Central, SR Legacy | Public domain |
| Bootstrap, Bootstrap Icons, Chart.js | `static/vendor/` | MIT |
| Test photo | NASA portrait of Eileen Collins (via scikit-image) | Public domain |

No software licence has been chosen for this project's own code, so no reuse rights are granted.

## Base paper

Y. Lao et al., "Dynamic Personalized Recipe Recommendations Based on Facial Health Recognition,"
*Applied Sciences*, vol. 14, no. 11, 4473, 2024. DOI: 10.3390/app14114473

## Academic and medical disclaimer

This is a student research prototype. Its outputs can be wrong. They are not medical advice, diagnosis
or treatment. See a qualified professional about any skin, diet or health concern.


## Recommendation engine, plan explanations and weekly feedback
* The plan is an explainable **hybrid rule engine** (safety exclusions first, then ordering by the person's answers). Each plan has a **Why this plan** section showing which answers shaped it. See `documentation/RECOMMENDATION_ENGINE.md` (root cause of repeated plans, coverage matrix, before/after for ten profiles) and `documentation/MODEL_ASSESSMENT.md` (model accuracies verified, why no recommender was trained).
* Items in a saved plan can be marked **Done, Skipped or Not suitable for me**. The Day-7 review collects structured feedback; the next plan is adjusted **only to be gentler or safer** and lists every change.
* Re-run the audit any time: `python scripts/audit_recommendations.py` (260 synthetic profiles: diversity, input coverage, safety violations). Compare any two versions with `python scripts/compare_profiles.py [project folder]`.
* Database: run `flask --app app db upgrade` once to add the `status` column (additive; existing records are kept).
* Scanning animation and soft scanning sound: `documentation/SCANNING_EXPERIENCE.md`.


## Recommendation refinement (final)
287-food database, preference-aware diet and exercise plans, 12-section PDF, reminder audit. See `documentation/FINAL_REFINEMENT_REPORT.md`.
Allergy and diet type always filter first; preferences only reorder safe foods; if fewer than three safe options exist the page says so.
Audit: 260 synthetic profiles, 0 constraint violations, identical output on repeat (`python scripts/audit_recommendations.py`). Full test suite: 597 passed.
These are software tests, not medical accuracy.

### Screenshots
| | |
|---|---|
| ![Results](documentation/final/en_desktop_results.jpg) | ![Exercise](documentation/final/en_desktop_exercise.jpg) |
| ![Hindi diet](documentation/final/hi_desktop_diet.jpg) | ![Tamil diet, phone](documentation/final/ta_mobile_diet.jpg) |
| ![PDF page 1](documentation/final/pdf_en_p1.jpg) | ![PDF meal plan, Tamil](documentation/final/pdf_ta_p4.jpg) |
