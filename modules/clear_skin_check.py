"""Stops the acne model from grading clear skin.

The acne model was trained only on ACNE04, where every photo has acne. It has four classes
(mild ... very severe) and no "clear" class, so a clear face still receives one of the four
grades, and the confidence can be high. Confidence therefore cannot tell clear skin apart.

This module gives a second, independent opinion that does not use the neural network: it
looks for small red spots that stand out from the surrounding skin. A grade is shown only
if BOTH the model returns one AND spots are found. Otherwise the grade is withheld and the
app falls back to the user's own answer.

Limits: the thresholds are first guesses. They have not been tested on clear-skin photos,
different skin tones or lighting. Freckles, moles, make-up, insect bites or a flushed
cheek can count as spots, and flat or pale acne can be missed. A missed spot only withholds
a grade (the safer error); a false spot can still let a grade through, which is why the
wording of the grade always says that it assumes acne is present.
"""
import cv2
import numpy as np

SPOT_REDNESS_EXCESS = 8       # CIELAB a* above the skin around the spot
BACKGROUND_WINDOW = 31        # pixels (the face is scaled to 512 px wide first)
MIN_SPOT_AREA, MAX_SPOT_AREA = 12, 600
MIN_SPOTS = 3                 # fewer than this: not enough evidence of acne
SKIN_REGIONS = ("forehead", "left_cheek", "right_cheek", "chin")   # not the nose or lips

NO_SPOTS_MESSAGE = ("No acne-like spots were measured in this photo, so no acne grade is "
                    "shown. The acne model cannot recognise clear skin, so its answer is "
                    "not used here. You can still enter what you see yourself.")
ASSUMPTION_NOTE = ("This grade assumes acne is present. The model has no clear-skin class; "
                   "spots were found by a separate colour check, which is only a rough guide.")


def spot_evidence(image_bgr: np.ndarray, masks: dict) -> dict:
    """Count small red spots on the forehead, cheeks and chin (no neural network)."""
    area = np.zeros(image_bgr.shape[:2], dtype=bool)
    for name in SKIN_REGIONS:
        if name in masks:
            area |= cv2.erode(masks[name], np.ones((7, 7), np.uint8)) > 0
    redness = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB)[:, :, 1]
    surroundings = cv2.medianBlur(redness, BACKGROUND_WINDOW)
    candidate = ((redness.astype(np.int16) - surroundings.astype(np.int16)) >= SPOT_REDNESS_EXCESS) & area
    candidate = cv2.morphologyEx(candidate.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(candidate)
    spots = int(sum(MIN_SPOT_AREA <= stats[i, cv2.CC_STAT_AREA] <= MAX_SPOT_AREA
                    for i in range(1, count)))
    return {"spots": spots, "needed": MIN_SPOTS, "evidence": spots >= MIN_SPOTS,
            "method": "red spots against surrounding skin (CIELAB a*), not a neural network"}


def apply_gate(result: dict, evidence: dict) -> dict:
    """Return the acne result to show: the model's grade only if spots were also found."""
    if not result.get("available"):
        return result                      # model missing or failed: nothing to gate
    if not evidence["evidence"]:
        return {"available": False, "withheld": True, "message": NO_SPOTS_MESSAGE,
                "spot_check": evidence}
    notes = list(result.get("notes", []))
    if ASSUMPTION_NOTE not in notes:
        notes.append(ASSUMPTION_NOTE)
    return {**result, "notes": notes, "spot_check": evidence}
