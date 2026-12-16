# Expert validation

Nothing in the app has been reviewed by a dermatologist or dietitian. Every rule file says
"Pending expert validation", and the app shows it. These sheets are for you to hand to the reviewers. Reviewers
should be told the app is a student wellness project and **not** a medical device.

## What the app already guards (automated tests)

- Allergy filter is strict: a dish with an allergen, or a typed allergy/dislike, is never offered.
- Uncertain acne predictions are not used; an unconfirmed AI acne grade is not used for skincare or diet advice;
  the user can accept, reject or override it; self-reported "none" always wins.
- Skin type falls back to self-report when the model is unavailable (it is currently unavailable).
- Exercise and lifestyle plans use only what the user typed. Nothing is inferred from the photo.
- Glycaemic load is never shown: no GI values with a licence are shipped.
- No cure, prevention or treatment claims were found by a keyword scan of `data/*.json` on 15 Dec 2026 (a
  keyword scan can miss wording; reviewers must read the text).

## Sheet A: dermatologist

Files: `data/skincare_rules.json` (also shown on the Skincare page and in the PDF). For each item mark **Agree /
Change / Remove** and write the change.

| # | Content to review | Agree / Change / Remove | Comment |
|---|---|---|---|
| A1 | Routine for oily, dry, normal skin (cleanser, moisturiser, sunscreen wording) | | |
| A2 | Care tips for each acne grade (none, mild, moderate, severe, very severe, unknown) | | |
| A3 | Wording of when to see a dermatologist, and the red-flag list | | |
| A4 | Sensitive-skin tips and the four preference options | | |
| A5 | Hygiene and precaution lists | | |
| A6 | Is advice for "very severe" acne safe to show at all without a clinician? | | |
| A7 | Acne grades from lesion counts (1-5, 6-20, 21-50, >50): is naming them mild/moderate/severe/very severe suitable for patients? | | |
| A8 | The experimental colour-based spot check and the "AI suggestion" wording: acceptable for a wellness tool? | | |
| A9 | Anything missing for darker skin tones (post-inflammatory marks, sunscreen advice)? | | |
| A10 | Disclaimers: sufficient? | | |

Reviewer name, qualification, registration number, date, signature: ______________________

## Sheet B: dietitian

Files: `data/food_data.csv` (84 foods, from INDB and USDA SR Legacy), `data/food_rules.json` (allergen and meat
keywords), `data/dishes.json`, `modules/diet.py` rules (acne note on free sugar), `data/gi_values.csv` (empty by
design).

| # | Content to review | Agree / Change / Remove | Comment |
|---|---|---|---|
| B1 | Allergen keyword lists (milk, wheat, peanut, tree nuts, soy, egg, fish, shellfish, sesame): missing words? | | |
| B2 | Ingredients marked "unknown" and handling of them | | |
| B3 | Vegetarian / vegan / eggetarian / non-vegetarian classification of each food | | |
| B4 | Portion sizes and the INDB serving-size problems already noted in `dishes.json` | | |
| B5 | The seven-day plan structure (meals per day, variety, repetition rule) | | |
| B6 | Calorie and macro targets by age, height, weight, activity | | |
| B7 | Wording linking diet and acne (kept to "foods with less free sugar"): is any evidence claim too strong? | | |
| B8 | Is it right to show nothing for glycaemic load until verified GI data exist? | | |
| B9 | Regional suitability (Tamil Nadu foods), religious or cultural restrictions missing | | |
| B10 | Conditions where the plan must not be shown (diabetes, kidney disease, pregnancy, eating disorders, under 18) | | |

Reviewer name, qualification, registration number, date, signature: ______________________

## Sheet C: exercise / lifestyle (physiotherapist or physician)

Files: `data/exercise_rules.json`, `data/lifestyle_rules.json`. Review activity intensity by experience level,
limitation handling (joints, back, breathlessness), stop signs, sleep, water and stress advice, and whether a
medical-clearance prompt is needed.

## After review

Record each decision in this file with date and reviewer; update the JSON files; remove "Pending expert
validation" only for files the reviewer approved in writing.
