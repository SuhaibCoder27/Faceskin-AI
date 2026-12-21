# FaceSkin AI - feature audit against the "complete wellness assistant" brief

Audit date: 21 December 2026. Baseline: commit `fc351b7`, identical to `origin/main` (GitHub backup
complete, working tree clean), 223 automated tests passing.

Legend: **Exists** = works and is tested. **Improved** = existed, changed in this session.
**Added** = new in this session. **Open** = not done, reason given.

| # | Brief item | State | Notes |
|---|---|---|---|
| 1 | Simple journey (upload, analyse, questions, plan, download) | **Added** | One short questionnaire (`/questions`) and one combined plan page (`/my-plan`) |
| 2 | Face detection, landmarks, regions, quality, blur, lighting, positioning guidance | Exists | YuNet + MediaPipe landmarks, five regions, blur/light/size/yaw checks, webcam guide |
| 2 | Under-eye region | **Added** | Measured and drawn; deliberately not labelled "dark circles" |
| 2 | Oily/dry/acne/redness/spots/pores/lines detected from the photo | **Open (on purpose)** | No labelled data exists here to test such detectors. Measurements are shown as measurements, never as findings |
| 3 | Better acne / skin-type models | **Open** | Needs better data and approved training. Models are unchanged and preserved. Skin type stays "uncertain" and needs the person's confirmation |
| 3 | Skin type from a short questionnaire | **Added** | Two questions give oily / dry / normal / combination; labelled "self-reported" |
| 4 | Essential questions only | **Added** | Age range, sensitivity, allergies, current products, concerns, diet, fitness, schedule, budget |
| 5 | Product recommendations | **Added** | Cleanser, moisturiser, sunscreen, optional serums with full detail. No brand names (none could be verified) |
| 6 | Morning and night routines with order/timing | **Improved** | Built from the product engine; adjusts for sensitivity, allergies, existing products |
| 7 | Indian diet, 7 days, allergy-aware | Exists / **Improved** | Existing engine kept; added mid-morning snack, per-meal timing, reason, precautions, vegetarian alternative |
| 8 | Exercise plan | Exists / **Improved** | Existing engine kept; fitness level and limits now come from the questionnaire |
| 9 | Homemade face packs | **Added** | Four low-risk packs, patch test, allergy filtering, hard stops for irritated skin |
| 10 | Daily timetable with custom timings | **Added** | Wake to sleep, editable times |
| 11 | Weekly planner with tick-off | **Added** | Progress is stored only in the browser |
| 12 | Results dashboard | **Added** | `/my-plan` collects everything; technical detail stays on `/results` and `/about` |
| 13 | PDF report | **Improved** | New sections for products, face packs, timetable, weekly plan |
| 14 | Safety | Exists / **Improved** | Photos in memory only, 30 min expiry, delete button; new hard-stop rules |

## Honest limits

* The acne model (57.0 %) and skin-type model (41.7 % Colab, 39.7 % local) are **not** improved.
  Improving them needs a better-labelled dataset and a training run, which the brief says needs approval.
* No dermatologist, dietitian or physiotherapist has reviewed any rule.
* Product brands and prices are not listed because nothing could be verified from an authoritative
  source in this environment. `data/products.json` has an `examples` field that is only shown when an
  entry carries a `source` and a `verified_on` date.
* Face-pack and routine content is general cosmetic guidance written for this project.
