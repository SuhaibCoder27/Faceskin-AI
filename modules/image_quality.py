"""Blur and lighting checks, plus lighting correction."""
import cv2
import numpy as np

import config


def blur_score(face_bgr: np.ndarray) -> float:
    """Variance of the Laplacian: a sharp image has strong edges (high value).

    The face is resized to a fixed width first so that the number does not
    depend on the camera resolution.
    """
    grey = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
    height = max(1, int(grey.shape[0] * 256 / grey.shape[1]))
    grey = cv2.resize(grey, (256, height), interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(grey, cv2.CV_64F).var())


def brightness_stats(face_bgr: np.ndarray) -> dict:
    grey = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
    return {
        "mean": float(grey.mean()),
        "p95": float(np.percentile(grey, 95)),
        "clipped": float((grey >= 250).mean()),
    }


def check_quality(face_bgr: np.ndarray) -> dict:
    """Return the measured values and a list of problems (empty = good)."""
    sharpness = blur_score(face_bgr)
    light = brightness_stats(face_bgr)
    problems = []

    # p95 helps to tell an under-exposed photo apart from a darker skin tone.
    if light["mean"] < config.DARK_MEAN or light["p95"] < config.DARK_P95:
        problems.append("The photo is too dark. Face a window or a brighter light.")
    elif light["mean"] > config.BRIGHT_MEAN or light["clipped"] > config.CLIPPED_FRACTION:
        problems.append("The photo is too bright. Avoid direct flash or strong sunlight.")

    if sharpness < config.BLUR_THRESHOLD:
        problems.append("The photo is blurry. Hold the camera steady and clean the lens.")

    return {
        "sharpness": round(sharpness, 1),
        "brightness": round(light["mean"], 1),
        "clipped_percent": round(light["clipped"] * 100, 1),
        "problems": problems,
    }


def correct_lighting(image_bgr: np.ndarray) -> np.ndarray:
    """Even out lighting with CLAHE on the lightness channel only.

    Colour channels (A and B in LAB) are left unchanged.
    """
    lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    lab[:, :, 0] = clahe.apply(lab[:, :, 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
