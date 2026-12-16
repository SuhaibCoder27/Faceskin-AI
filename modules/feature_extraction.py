"""Measurable visual features for each facial region.

These are image measurements (colour, brightness, texture). They change with
the camera and lighting and are NOT clinical measurements of skin health.
"""
import cv2
import numpy as np

# Short explanations shown on the results page.
DESCRIPTIONS = {
    "redness": "Average red-green value (CIELAB a*). Higher means a redder colour.",
    "shine": "Percentage of pixels that are much brighter and paler than the face average.",
    "texture": "Local brightness variation after removing smooth shading.",
    "roughness": "Average edge strength (Sobel gradient). A proxy, not true roughness.",
    "brightness": "Average lightness (CIELAB L*, 0 to 100).",
    "lbp_uniformity": "Share of 'uniform' Local Binary Patterns. Higher means a more regular texture.",
}


def local_binary_pattern(grey: np.ndarray) -> np.ndarray:
    """8-neighbour LBP: each pixel becomes a number from 0 to 255.

    A bit is 1 when that neighbour is at least as bright as the centre pixel.
    """
    padded = np.pad(grey.astype(np.int16), 1, mode="edge")
    centre = padded[1:-1, 1:-1]
    offsets = [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0)]
    height, width = grey.shape
    codes = np.zeros((height, width), dtype=np.uint8)
    for bit, (dy, dx) in enumerate(offsets):
        neighbour = padded[dy:dy + height, dx:dx + width]
        codes |= ((neighbour >= centre).astype(np.uint8) << bit)
    return codes


def _is_uniform(code: int) -> bool:
    """Uniform patterns change between 0 and 1 at most twice around the circle."""
    bits = [(code >> i) & 1 for i in range(8)]
    return sum(bits[i] != bits[(i + 1) % 8] for i in range(8)) <= 2


UNIFORM_CODES = np.array([_is_uniform(c) for c in range(256)])


def circular_mean_hue(hue: np.ndarray) -> float:
    """Hue is an angle, so 179 and 1 are neighbours. Result is in degrees."""
    radians = np.deg2rad(hue.astype(np.float64) * 2)
    mean = np.arctan2(np.sin(radians).mean(), np.cos(radians).mean())
    return float(np.rad2deg(mean) % 360)


def extract_features(image_bgr: np.ndarray, masks: dict, corrected_bgr: np.ndarray) -> dict:
    """Measure every region. Colour uses the original, texture the corrected image."""
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    grey = cv2.cvtColor(corrected_bgr, cv2.COLOR_BGR2GRAY)

    detail = grey.astype(np.float32) - cv2.GaussianBlur(grey, (0, 0), 3).astype(np.float32)
    gradient = cv2.magnitude(cv2.Sobel(grey, cv2.CV_32F, 1, 0),
                             cv2.Sobel(grey, cv2.CV_32F, 0, 1))
    lbp = local_binary_pattern(grey)

    # "Shine" is judged relative to the person's own skin, not a fixed value.
    all_skin = np.zeros(grey.shape, dtype=bool)
    for mask in masks.values():
        all_skin |= mask > 0
    typical_value = np.median(hsv[:, :, 2][all_skin])
    typical_saturation = np.median(hsv[:, :, 1][all_skin])

    results = {}
    for name, mask in masks.items():
        # Shrink the mask slightly so region borders (hair, lips) are ignored.
        inner = cv2.erode(mask, np.ones((3, 3), np.uint8)) > 0
        if not inner.any():
            inner = mask > 0
        hue, saturation, value = (hsv[:, :, i][inner] for i in range(3))
        shiny = (value > typical_value + 30) & (saturation < typical_saturation * 0.75)
        blue, green, red = (image_bgr[:, :, i][inner].mean() for i in range(3))

        results[name] = {
            "redness": round(float(lab[:, :, 1][inner].mean() - 128), 2),
            "shine": round(float(shiny.mean() * 100), 2),
            "texture": round(float(detail[inner].std()), 2),
            "roughness": round(float(gradient[inner].mean()), 2),
            "brightness": round(float(lab[:, :, 0][inner].mean() * 100 / 255), 2),
            "lbp_uniformity": round(float(UNIFORM_CODES[lbp[inner]].mean() * 100), 2),
            "hue": round(circular_mean_hue(hue), 1),
            "saturation": round(float(saturation.mean() / 255 * 100), 1),
            "value": round(float(value.mean() / 255 * 100), 1),
            "mean_colour": f"#{int(red):02x}{int(green):02x}{int(blue):02x}",
        }
    return results
