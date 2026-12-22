# Manual testing guide (consented photos)

Purpose: see whether the app behaves sensibly and whether the advice is useful and different for different people.
**This is not an accuracy test.** What you see, or what testers say, is not proof that a model is accurate. Do not quote it as accuracy.

## Before you start

1. Start the app: double-click `run.bat`, open <http://127.0.0.1:5000>. It uses Acne V1 (default). Leave the V2 switch off unless you want the
   developer panel (set `FACESKIN_EXPERIMENTAL_ACNE_V2=1` in `.env`, restart).
2. Get **written or chat consent** from each person: the photo is only used on your PC for this test, is not uploaded or shared, and is deleted after (use the app's "Delete my data" button and delete the file).
3. Photos: front-facing, one face, face at least 180 px wide (use the original file, not one sent through a chat app), face in light, no filter.
4. Keep a simple sheet (a spreadsheet is fine): person code (P1, P2...), scenario, what the app said, what you expected, "advice useful? (1-5)", notes. Use codes, not names.

## For every photo (about 5 minutes)

1. **Upload** (`/upload`), tick consent, choose the photo. Expect: the Results page, or a clear "retake" message that says why.
2. **Results**: check the face box and region outlines sit on forehead, cheeks, nose, chin; the "measured" picture should not include hair, eyes, lips. Under-eye bands should sit just below the eyes.
3. **Questionnaire** (`/questions`): answer honestly, especially "how does your skin feel". Your plan uses **your answers**, not the photo.
4. **Skincare**: if the photo suggests an acne grade, choose Yes or No. Expect: until you accept it, advice uses only what you select.
5. **My plan** (`/my-plan`): read each part and ask "would I follow this?":
   * cleanser, moisturiser, sunscreen: right type for the skin type you chose, with when to use each and how much; morning and night routines in a sensible order (sunscreen last in the morning);
   * Indian diet: matches your vegetarian / non-vegetarian choice and allergies, and has no foods you excluded;
   * exercise: suits your fitness level and minutes; face packs: only gentle kitchen ingredients, with patch-test advice and a "not a cure" note;
   * daily timetable and weekly planner: realistic times, no clashes.
6. **PDF report**: download it, open it, check that nothing is cut off and that it matches the screen.
7. **Delete my data**, then confirm Results says "No results yet".

## Scenarios

| # | Scenario | What to do | What a good result looks like |
|---|---|---|---|
| 1 | Oily skin | Answer "shiny everywhere" | Lighter, oil-free-type products, light sunscreen and oil-balancing packs (judge whether each suits oily skin) |
| 2 | Dry skin | Answer "tight" | Richer, gentle products and hydrating packs, nothing drying |
| 3 | Normal skin | Answer "comfortable" | Simple routine; nothing harsh |
| 4 | Combination | Answer "shiny T-zone only" | Light lotion routine; packs for the T-zone differ from cheeks |
| 5 | Visible acne | Photo of someone with spots; say acne "mild/moderate/severe" yourself | Spot count shown by the clear-skin check; plan adds acne-suitable steps; **severe: advice to see a dermatologist**. Note whether the photo grade agrees with the person's own report, but do not call it accuracy |
| 6 | Clear-looking skin | Photo with no visible acne | The acne grade should be **withheld** ("no acne-like spots measured"). If a grade appears on clear skin, write it down: that is a known weakness |
| 7 | Different skin tones | Light, medium and dark skin, same lighting | Face found, regions measured, no "retake" for tone alone. Redness and brightness values are less reliable on darker skin: record problems, do not fix by guessing |
| 8 | Poor lighting | Dim room, or strong side light | A message to retake in better light is the **correct** answer. Wrong: confident results from a very dark photo |
| 9 | Blurred photo | Move the camera | "Too blurry" message |
| 10 | Hair over forehead | Fringe covering the forehead | Forehead excluded or "too little clear skin"; advice must not rely on the hidden region |
| 11 | Webcam | `/scanner`, allow the camera, face the light | Capture works, the same checks apply; compare with a phone photo of the same person |
| 12 | Bad inputs | Two faces, a mask, sunglasses, side view, a non-face picture | A clear retake message each time; never a crash or a made-up result |

## What to look for in the advice

* **Personalised:** change one answer (skin type, diet, allergy, fitness) and check that the plan changes accordingly.
* **Safe:** no medical claims, no strong actives suggested without a patch-test or doctor note, allergies respected, severe acne sends to a doctor.
* **Honest:** result pages say experimental or uncertain where they are; no accuracy figure on the main screens.
* **Useful:** ask the person, "would you follow this plan?" and note why not. A dermatologist or dietitian review is still needed; none has happened.

## What not to conclude

Five or ten people agreeing with the app does not show the models are accurate. Model accuracy needs graded labels (see
[ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md](ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md)). Skin type from the photo is not reliable (41.7 % test, about the same as always guessing "normal"); the plan uses your answers for that reason.

Never commit these photos or notes with names to git (`datasets/` and `uploads/` are ignored; keep the sheet outside the repo).
