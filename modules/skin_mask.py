"""Keeps only real skin pixels inside each facial region.

The region polygons come from landmarks, so they can still contain eyes, eyebrows, lips,
teeth, hair (a fringe over the forehead) and background. This module removes them in two steps:

1. Geometry from landmarks: eyes, eyebrows, the whole mouth (lips and teeth) and everything
   outside the face outline are cut out. No colour is involved.
2. Colour, judged against THIS person's own skin: the typical skin colour is the median of the
   cheeks, nose and chin pixels that survived step 1. A pixel is dropped when it is much darker,
   or has a clearly different yellow-blue (b*) or greyer red-green (a*) value than that median,
   measured in units of the person's own spread. There is no fixed skin-colour range, so the
   same rule works for light and dark skin.

Pixels that are only brighter or redder than the person's skin are NOT dropped: that is what
shine and redness look like, and they are the very things being measured.

A region with too few valid skin pixels is reported as unavailable instead of being measured.

Limits (not validated on many people): hair almost the same colour and brightness as the skin,
very strong make-up, a beard on the chin or cheeks, and heavy shadows can be missed or can be
wrongly dropped. See evaluation/opencv/skin_masks.json for what was measured.
"""
import cv2
import numpy as np

# MediaPipe face-mesh landmark numbers. "Left" and "right" are the person's own.
RIGHT_EYE = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
LEFT_EYE = [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]
RIGHT_BROW = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
LEFT_BROW = [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
LIPS_OUTER = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400,
             377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
CORE_REGIONS = ("left_cheek", "right_cheek", "nose", "chin")   # least likely to hold hair

K = 3.0                                    # tolerance, in units of the person's own spread
SPREAD_FLOOR = {"L": 7.0, "a": 3.0, "b": 3.5}   # so a very even photo does not become too strict
MIN_VALID_PIXELS = 400                     # same size as face_regions.MIN_REGION_PIXELS
MIN_VALID_PIXELS_SMALL = 100               # under-eye bands are small by nature
MIN_VALID_FRACTION = 0.40                  # of the polygon
MIN_COMPONENT = 30                         # specks smaller than this are dropped


def _lab(image_bgr: np.ndarray) -> np.ndarray:
    """L* in 0-100, a* and b* centred on 0."""
    lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[:, :, 0] *= 100 / 255
    lab[:, :, 1:] -= 128
    return lab


def _fill(shape, landmarks, indices, grow: int = 0) -> np.ndarray:
    mask = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(mask, [landmarks[indices].astype(np.int32)], 255)
    if grow:
        size = 2 * grow + 1
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
    return mask


def geometric_exclusion(shape, landmarks: np.ndarray) -> np.ndarray:
    """255 where a pixel is NOT skin: eyes, brows, the mouth, and anything outside the face oval."""
    eye_width = float(np.linalg.norm(landmarks[33] - landmarks[133]))
    grow = max(2, int(round(eye_width * 0.12)))
    excluded = np.zeros(shape[:2], np.uint8)
    for eye in (RIGHT_EYE, LEFT_EYE):
        excluded |= _fill(shape, landmarks, eye, grow)           # lids and lashes
    for brow in (RIGHT_BROW, LEFT_BROW):
        excluded |= _fill(shape, landmarks, brow, grow)
    excluded |= _fill(shape, landmarks, LIPS_OUTER, max(2, grow // 2))   # lips and teeth
    inside = _fill(shape, landmarks, FACE_OVAL)
    inside = cv2.erode(inside, np.ones((5, 5), np.uint8))
    excluded[inside == 0] = 255
    return excluded


def skin_reference(lab: np.ndarray, masks: dict, excluded: np.ndarray):
    """Median and spread of L*, a*, b* of the core regions. None if too little to judge."""
    core = np.zeros(excluded.shape, bool)
    for name in CORE_REGIONS:
        if name in masks:
            core |= masks[name] > 0
    core &= excluded == 0
    if core.sum() < MIN_VALID_PIXELS:
        return None
    pixels = lab[core]
    median = np.median(pixels, axis=0)
    # Median absolute deviation, scaled so it matches a standard deviation for normal data.
    spread = 1.4826 * np.median(np.abs(pixels - median), axis=0)
    spread = np.maximum(spread, [SPREAD_FLOOR["L"], SPREAD_FLOOR["a"], SPREAD_FLOOR["b"]])
    return median, spread


def _colour_ok(lab: np.ndarray, reference, allow_dark: bool) -> np.ndarray:
    median, spread = reference
    z = (lab - median) / spread
    ok = np.abs(z[:, :, 2]) <= K                 # yellow-blue: hair, background, clothing
    ok &= z[:, :, 1] >= -K                       # only 'greyer' red-green is rejected, never redder
    if not allow_dark:
        ok &= z[:, :, 0] >= -K                   # only darker is rejected, never brighter (shine)
    return ok


def _clean(mask: np.ndarray) -> np.ndarray:
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    keep = np.zeros_like(mask)
    for i in range(1, count):
        if stats[i, cv2.CC_STAT_AREA] >= MIN_COMPONENT:
            keep[labels == i] = 255
    return keep


REASONS = {
    "forehead": "Hair or a fringe covers most of the forehead.",
    "default": "Too little clear skin is visible in this region.",
}


def refine(image_bgr: np.ndarray, landmarks: np.ndarray, masks: dict, small: tuple = (),
           reference_masks: dict = None):
    """Return (valid_masks, report).

    valid_masks holds only the regions with enough real skin. report says, for every region
    asked about: polygon pixels, valid pixels, valid percent, available, and a reason if not.
    `small` names regions (the under-eye bands) judged against a smaller pixel minimum, and
    whose darker-than-average pixels are kept, because that is what is being measured there.
    `reference_masks` are the regions the person's skin colour is learnt from (default: `masks`).
    """
    lab = _lab(image_bgr)
    excluded = geometric_exclusion(image_bgr.shape, landmarks)
    reference = skin_reference(lab, reference_masks or masks, excluded)
    valid, report = {}, {}
    for name, polygon in masks.items():
        area = int(cv2.countNonZero(polygon))
        geometric = (polygon > 0) & (excluded == 0)
        if reference is None:
            candidate = geometric
        else:
            candidate = geometric & _colour_ok(lab, reference, allow_dark=name in small)
        cleaned = _clean(candidate.astype(np.uint8) * 255)
        count = int(cv2.countNonZero(cleaned))
        fraction = count / area if area else 0.0
        minimum = MIN_VALID_PIXELS_SMALL if name in small else MIN_VALID_PIXELS
        available = reference is not None and count >= minimum and fraction >= MIN_VALID_FRACTION
        report[name] = {"polygon_pixels": area, "valid_pixels": count,
                        "valid_percent": round(100 * fraction, 1), "available": bool(available)}
        if available:
            valid[name] = cleaned
        else:
            report[name]["reason"] = REASONS.get(name, REASONS["default"])
    return valid, report


def measured_preview(image_bgr: np.ndarray, valid: dict) -> np.ndarray:
    """The photo with every pixel that was NOT measured dimmed, so the person can see what was used."""
    keep = np.zeros(image_bgr.shape[:2], bool)
    for mask in valid.values():
        keep |= mask > 0
    dimmed = (image_bgr.astype(np.float32) * 0.35 + 255 * 0.15).astype(np.uint8)
    return np.where(keep[:, :, None], image_bgr, dimmed)
