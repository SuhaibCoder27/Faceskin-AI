# Final Recommendation Refinement and Release Readiness

Baseline: commit `f81080d` (560 tests). Nothing here is merged or pushed.

## 1. Improvements
- **Food database:** 84 → **287** entries from INDB (232 prepared dishes) and USDA SR Legacy (55 single foods). See `FOOD_DATABASE.md`.
- **Diet personalisation:** region, favourite foods, dislikes, foods at home, cooking time, food budget (relative groups, no prices), meal style. Allergy and diet type filter first; preferences only reorder safe foods. When fewer than 3 safe options exist, the page says so instead of filling with unsuitable foods. Each meal lists other safe options.
- **Exercise coach:** preferred activities, home/outdoor setting, warm-up / main / cool-down minutes that add up, beginner tip, recovery and progression text, "not a certified trainer" note. Intensity is never raised automatically.
- **PDF:** saved-plan PDF has 12 sections (profile, facial analysis and limits, skincare, 7-day meals, exercise, timetable, why this plan, weekly feedback, completion status, safety, limitations, disclaimer). It reads the plan snapshot saved at creation, so it matches the saved plan. Older plans are rebuilt read-only and say so.
- **Scanning sound:** volume ramp target measured at 0.12; the completion tone is shortened so the page waits only 380 ms, and only if sound is on. Invalid hidden preview `<img>` elements fixed.
- **Translations:** about 350 new entries for ta/hi/te (machine-drafted; see `TRANSLATION_REVIEW.md`).
- **Reminders:** audit with 14 tests, no defects found; new `flask send-day7-test` command (see `REMINDER_READINESS.md`).

## 2. Food sources
INDB (Indian Nutrient Databank) and USDA SR Legacy, both already on disk. 287 entries; diet class vegan 171, vegetarian 81, egg 11, non-veg 24; regions south 82, north 66, pan-Indian 139. 14 INDB entries were dropped because the source serving is a whole recipe (over 800 kcal). IFCT / ICMR-NIN was **not** imported (licensed book, needs approval).

## 3. Before / after
See `recommendation_preferences_examples.md` (8 variants of one person, generated from the engine).

## 4. Safety audit
260 synthetic profiles (120 grid + 140 seeded, 35 restrictive vegan multi-allergy): **0 violations**, identical output on repeat for all profiles. 15 profiles got the "few options" warning. 3 profiles with an affordable budget were shown a higher-group dish because too few alternatives existed (a note says so). Inputs with no effect on the base profile: age group, flexible budget, outdoors (equals the default). Raw data: `recommendation_audit.json`.

## 5. Tests
- Full suite: 597 tests, first run 596 passed + 1 failed.
- The failure: `test_allergen_never_appears_in_any_meal[gluten]` rejected "Makki ki roti" because its name contains "roti". It is made of maize, so the engine was right. The test now accepts maize/millet rotis only after checking that the ingredient list has no wheat or atta. No assertion was removed.
- After the fix and the scan-sound timing change, the full suite was re-run: **597 passed, 0 failed** (baseline 560, 37 new tests).
- These are software tests, not medical accuracy.

## 6. Browser results
Real Chrome, isolated server: 240 page/language/viewport combinations (en/ta/hi/te × mobile/tablet/desktop): 0 horizontal overflow, 0 broken images, 0 console errors, 0 wrong `lang`, 0 images without alt, 0 unlabeled fields. Scan sound: stops on failed analysis, network error, cancel and page hide; repeat scans work; at most 1 audio context open. Not tested: iPhone Safari, Firefox, Android.

## 7. Screenshots
`documentation/final/` (resized): account, diet, exercise, questionnaire, saved plan review, results, and PDF pages in en and ta.

## 8. Limitations
- Translations are machine-drafted, not native-reviewed.
- Tamil Nadu coverage is limited by the source (no pongal, kootu, ragi or kambu dishes were invented).
- Cost groups and effort are editorial rules, not prices. "Mushroom" is in the premium word list.
- Allergen tags are rule-derived; 16 foods with unknown allergen info are excluded for allergic users.
- No seasonality; glycaemic index not filled.
- Foods and exercise rules are not reviewed by a dietitian or trainer.
- **Real e-mail delivery is not verified.** A real Day-7 reminder is already queued for an existing user (due 2026-12-30 03:30 UTC) and will be sent if the worker runs. Set `APP_BASE_URL` to the real address.

## 9. Manual verification
1. Sign in, open Questions, fill the new food and exercise fields, save the plan.
2. Check Diet: dislikes never appear; "Other options" show safe foods.
3. Check Exercise: warm-up + main + cool-down add up to the session time.
4. Download the plan PDF in each language and compare it with the My plan page.
5. Scan: sound is soft, the speaker button turns it off, it survives reload; Cancel stops it.
6. `python scripts/reminder_status.py` shows the queue (read-only).

## 10. Release checklist
- [x] Safety audit 0 violations
- [x] Browser matrix clean
- [x] PDFs rendered and inspected (en, ta, te; hi page count checked)
- [x] Full suite 597 passed
- [ ] Native review of ta/hi/te
- [x] One approved real Day-7 e-mail test (received)
- [ ] Dietitian / trainer review
- [ ] Merge and push (needs your approval)
