# Recommendation engine: audit, root cause and upgrade

*Software verification on synthetic profiles. It shows that answers change the plan and that safety rules hold. It is **not** evidence of clinical accuracy.*

## 1. Are different users really getting the same recommendations?

**Partly yes, and the cause was found.** Measured on 120 synthetic people before any change
(`scripts/audit_recommendations.py`, baseline kept in this document):

| Finding (before) | Evidence |
|---|---|
| **Fitness level changed nothing.** "Some activity" and "Active most days" got the same week. | Coverage run: changing the level changed no part of the plan. |
| **Everyone who was not a beginner got jogging**, including people aged 46-60, people with "some activity", and people with severe acne who were only slightly active. | `compare_profiles.py`: 6 of 10 sample people (B, E, F, G, I, J) were given Jogging. |
| **Age only shuffled the diet.** The random seed used the age number, so two adults of different ages got differently ordered meals for no nutritional reason, which made plans look "different" without being so. | `diet.py` seed list contained `age`. All 120 plans were "distinct" although the 120 profiles contain only 104 distinct sets of answers that matter, so at least 16 plans differed purely because of the shuffle. |
| **The questionnaire never collected a fitness goal.** `fitness_goal` was hard-coded to "general" for everyone until the person found the Exercise page. | `questionnaire.parse`. |
| **A saved profile was not used after sign-in.** Answers live in server memory. After a server restart, a timeout or a new sign-in, a signed-in person saw the empty, generic pages again although their answers were saved in the database. | `app.current()` read only memory. This is the most likely reason a returning user "sees the same thing as everybody". |
| **No weekly feedback reached the next plan.** Only a free-text note was stored. | `plans.close_plan`. |
| **No explanation of why.** Nothing showed which answers shaped the plan. | n/a |

What was already fine: skin type, acne, sensitivity, concerns, allergies, dislikes, diet type, restrictions, limitations, minutes, meal times and bedtime all changed the plan. Safety rules (allergens, diet class, limitations, face packs) had **0 violations** before and still have 0.

## 2. What was changed

1. **Saved answers are restored** for signed-in users whenever memory is empty (`plans.visitor_data`, used by `app.current()` and the account pages). Other accounts never see them (tested).
2. **Exercise has three tiers** from the person's own answers: *gentle* (beginner or mostly sitting: two rest days, 30 min cap, no jogging), *moderate* (no jogging) and *advanced* (active most days: jogging allowed only for adults 18-64 without a limitation that forbids it). Each day shows an intensity label.
3. **Fitness goal is asked** in the questionnaire (optional, defaults to general fitness).
4. **Diet order no longer depends on age.** The order still depends on everything that really changes which foods are suitable.
5. **"Why this plan"** (`modules/explain.py`): lists only the answers that changed the plan and the rules that fired, plus what is deliberately *not* used (the photo never decides diet or exercise; budget does not change meals because the food data has no prices).
6. **Done / Skipped / Not suitable for me** on every item. "Not suitable" is left out of the totals so it never counts against the person.
7. **Structured weekly feedback** (irritation, exercise difficulty, meals, regularity, time, skin change, foods to leave out). `modules/adapt.py` applies it to the *next* plan **only in the gentler direction**: irritation makes skincare treat the skin as sensitive and switches face packs off; "too hard" lowers the level and shortens sessions; "less time" caps sessions at 20 minutes; disliked or unsuitable foods are left out. "Too easy" or a high completion rate **never** raises anything. Every change is listed on the new plan.
8. Migration `a1c4e7b90f21` adds one column (`status`) with default `done`, so every existing record keeps its meaning. No user or plan data is touched.

## 3. Architecture (hybrid, rule-based, explainable)

```
photo -> OpenCV regions + CNN suggestions -> person accepts / rejects  --\
questionnaire (age group, skin feel, sensitivity, concerns, allergies,    >-> safety and eligibility rules (hard exclusions first)
 products in use, diet, dislikes, fitness, limits, minutes, times, budget) /        |
weekly feedback (gentler-only adjustments) ---------------------------------------->  content-based ordering of what is left
                                                                                          |
                                                          saved plan (per account) -> dashboard -> PDF, with "Why this plan"
```
* **Hard exclusions come first** (allergens, diet class, limitations, irritation, prescription use, acne severity for face packs). Preferences only order what survives.
* **Uncertain AI is never used silently.** The skin-type model (41.7% test accuracy) and acne model (57.0%) are suggestions that the person must accept; otherwise their own answers are used (`skincare.resolve_condition`).
* **Deterministic.** The same effective answers always give the same plan (tested on 120 profiles). Nothing is randomised to look different.
* **No trained recommender.** See `MODEL_ASSESSMENT.md`.

## 4. Recommendation-input coverage matrix (after)

Every row changes one answer from a fixed baseline person (vegetarian, comfortable skin, some activity, 30 min).

| Input changed (everything else fixed) | Parts of the plan that changed |
|---|---|
| age group | **nothing (by design)** |
| age group (under 18) | diet, exercise |
| skin type (feel) | skincare, packs |
| acne level | skincare, packs, diet, timetable |
| sensitivity | skincare |
| concerns | skincare |
| allergies | skincare, diet |
| typed allergies | skincare, diet |
| dislikes | diet |
| existing products | skincare |
| prescription product | skincare, packs, timetable |
| skin irritated | packs, timetable |
| diet type | diet |
| vegan | diet |
| food restrictions | diet |
| fitness level | exercise |
| fitness beginner | exercise |
| fitness goal | exercise |
| exercise minutes | exercise, timetable |
| limitations | exercise |
| exercise time of day | timetable |
| budget (low, nothing to trim) | **nothing (by design)** |
| budget (flexible) | **nothing (by design)** |
| budget (low, when a serum would be chosen) | skincare |
| wake time | timetable |
| bedtime | timetable |
| lunch time | timetable |

*"Nothing (by design)"*: an adult's age group between 18 and 64 has no rule behind it, so it correctly changes nothing; budget only matters when a serum would otherwise be chosen.
Collected but **not** used: *Likes* (never collected), *regional food* other than "South Indian", and *available ingredients* (not collected). Meals are not budget-adjusted because the food table has no prices; inventing prices would be fabrication.

## 5. Diversity, reproducibility and safety (120 synthetic profiles, after)

| Measure | Result |
|---|---|
| Distinct effective answer sets | 104 |
| Distinct complete plans | 104 (one per effective answer set) |
| Same effective answers but different plans | 0 |
| Distinct skincare / diet / exercise outputs | 45 / 61 / 96 (before: 45 / 94 / 28) |
| Safety violations (allergen, diet class, banned DIY ingredient, limitation, jogging for unsuitable people, face pack despite irritation or prescription) | **0** |
| Reproducible on re-run | True |

The diet output count fell from 94 to 61 on purpose: the lost "variety" was the age shuffle. Exercise rose from 28 to 96 because level now matters.

## 6. Before and after for ten very different people

Produced by `scripts/compare_profiles.py` (run against commit `c8f2a5e` and the current tree). Meals are the first item of breakfast, lunch and dinner for Monday-Wednesday.
See `recommendation_before_after.md` for the full side by side. In short:

* **Exercise**: people with only "some activity" (B, E, F, G, I, J) previously got jogging on Saturday; now they get brisk walking. Beginners (A, D) now get two rest days. D (60+, knee) and H (heart/BP) were already safe and stay safe.
* **Diet**: the order differs because age no longer shuffles it. Allergen, diet-class and dislike exclusions are unchanged and re-verified.
* **Skincare, face packs, timetable**: unchanged for these ten people, which is correct: those rules already used the right answers.

## 7. Known limits

* The food table has 84 foods, so a vegan person with several allergies has a short list and some repetition is unavoidable. More foods need a licensed source; none were invented.
* Product advice names *types and ingredients*, never brands, and is marked as pending expert validation.
* Skin changes cannot be measured from a photo here; "completion" counts ticked items, not skin health.
* The PDF of the current session plan does not yet print the "Why this plan" panel (it is on screen and in the saved plan view).
