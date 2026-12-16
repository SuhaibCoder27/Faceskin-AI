"""Warnings about how far the measurements of one photo can be trusted.

These do not reject a photo. They tell the user that a number may be affected
by lighting or by something covering the skin. Thresholds were chosen for this
prototype and have not been validated on many people or skin tones.
"""
import cv2
import numpy as np

from modules.face_regions import LABELS

SIDE_LIGHT_DIFFERENCE = 30     # lightness gap between the two cheeks (0-255)
COLOUR_DISTANCE = 16           # CIELAB a/b distance from the person's own skin colour
UNLIKE_SKIN_SHARE = 0.35       # share of a region allowed to look unlike skin
CLIPPED_SHARE = 0.05           # share of pure-white or pure-black pixels


def region_warnings(image_bgr: np.ndarray, masks: dict) -> list:
    """Compare each region with the person's own skin, never a fixed skin colour."""
    lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    grey = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    inside = {name: mask > 0 for name, mask in masks.items() if (mask > 0).any()}
    if not inside:
        return []
    # The median over regions is not pulled far by one covered region.
    typical = np.median([np.median(lab[:, :, 1:][m], axis=0) for m in inside.values()], axis=0)

    warnings = []
    for name, mask in inside.items():
        distance = np.linalg.norm(lab[:, :, 1:][mask] - typical, axis=1)
        if (distance > COLOUR_DISTANCE).mean() > UNLIKE_SKIN_SHARE:
            warnings.append(f"{LABELS[name]}: the colour differs from the rest of your skin. "
                            "Hair, a mask, glasses or coloured light may be covering it.")
        if ((grey[mask] >= 250) | (grey[mask] <= 8)).mean() > CLIPPED_SHARE:
            warnings.append(f"{LABELS[name]}: parts are pure white or pure black, so shine, "
                            "colour and texture there are unreliable.")

    cheeks = [float(np.median(lab[:, :, 0][inside[n]]))
              for n in ("left_cheek", "right_cheek") if n in inside]
    if len(cheeks) == 2 and abs(cheeks[0] - cheeks[1]) > SIDE_LIGHT_DIFFERENCE:
        warnings.append("Light falls mostly on one side of the face. Do not compare the "
                        "left and right values; retake facing the light.")
    return warnings
