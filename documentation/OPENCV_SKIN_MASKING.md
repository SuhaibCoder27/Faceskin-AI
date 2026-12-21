# OpenCV skin masking: what changed and what it achieved

## Problem
The five face regions were plain landmark polygons. A fringe over the forehead, brows, eyelashes or the edge of
the face was averaged in with the skin, so redness, brightness, shine and texture were partly measurements of hair.

## Method (`modules/skin_mask.py`)
1. **Geometry from landmarks.** Eyes, brows, lips (and so teeth) and everything outside the face oval are removed.
2. **Colour relative to the person's own skin, not fixed thresholds.** The reference is the median and spread (MAD)
   in Lab colour of the cheeks, nose and chin. A pixel is dropped when it is much darker than that person's skin
   (hair), has a different yellow-blue value, or is much greyer. Brighter and redder pixels are kept on purpose,
   because they are the shine and redness being measured. Nothing depends on an absolute skin colour, so it adapts
   to light and dark skin.
3. **Clean-up.** Morphological opening and removal of specks under 30 pixels.
4. **Unavailable regions.** Fewer than 400 valid pixels (100 for under-eye), or under 40 % of the polygon valid:
   the region is reported "Not measured" with a reason and is excluded from every number, chart, the page and the PDF.
   Fewer than 3 usable regions asks for a retake.

The results page has an "Only skin that was measured" view so the user can see exactly which pixels were used.

## Measured evidence (`python scripts/evaluate_skin_masks.py`, numbers only in `evaluation/opencv/skin_masks.json`)
Data: 200 sampled photos from the local Kaggle face set (labels unverified). 148 had one detectable face and landmarks.
By skin-tone band (ITA): very light 58, light 29, intermediate 28, tan 19, brown 9, dark 5.

**Controlled fringe test.** A hair-coloured fringe was painted over 30 % of the forehead (5 hair colours, real faces)
and forehead brightness (L\*) compared with the clean photo. Median absolute error:

| Hair colour | Old polygon | New mask | Forehead wrongly flagged unavailable |
|---|---|---|---|
| black | 18 | 0.35 | 6 / 140 |
| dark brown | 14.9 | 0.37 | 6 / 140 |
| red | 10.1 | 0.45 | 5 / 140 |
| blonde | 3.1 | 0.40 | 3 / 140 |
| grey | 2.9 | 0.44 | 6 / 140 |

At 60 % cover the forehead is reported unavailable in 82 to 97 % of cases. The rest slip through (blonde, red and
grey about 16 to 18 %, black about 3 %) and are still contaminated, so the 60 % row is only a partial fix. The "new
mask" errors above are for the cases where the forehead survived.

**Other findings**
- Median valid skin is about 83 to 87 % of the forehead and 87 to 100 % of cheeks, nose and chin.
- Cheeks are the most often unavailable (hands on the face, hair, tilted faces).
- The dark-skin band has only 5 photos, so its numbers (for example a right-cheek median of 41.8 %) are not reliable.
- A skin-coloured hand on the cheek is kept, because it cannot be told from skin by colour.
- Contact sheets were checked by eye once: fringe, brows, eyes, lips and teeth are cut out sensibly across tones.

## Limits
- The test is painted, not real, hair; real hair has texture and shadows.
- Not a validated measurement of redness or skin health. Values still change with lighting and camera.
- Only about 148 faces, mostly light skin. Needs consented photos across skin tones before any claim of fairness.
- Two existing tests had to change because the astronaut fixture's fringe now correctly makes its forehead
  "not measured" (`test_vision.py::test_full_analysis_without_models`, `test_skin_model_integration.py::test_both_models_work_through_the_whole_app`).
