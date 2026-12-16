"""Cut the face into forehead, cheeks, nose and chin using landmarks."""
import cv2
import numpy as np

# Each list holds MediaPipe landmark numbers that outline one region.
# "Left" and "right" mean the person's own left and right.
REGIONS = {
    "forehead": [103, 67, 109, 10, 338, 297, 332, 293, 334, 296, 336, 9, 107, 66, 105, 63],
    "left_cheek": [345, 346, 347, 348, 329, 371, 423, 426, 436, 416, 433, 376, 352],
    "right_cheek": [116, 117, 118, 119, 100, 142, 203, 206, 216, 192, 213, 147, 123],
    "nose": [6, 196, 174, 198, 49, 64, 98, 97, 2, 326, 327, 294, 279, 420, 399, 419],
    "chin": [204, 182, 83, 18, 313, 406, 424, 431, 395, 369, 396, 175, 171, 140, 170, 211],
}

LABELS = {
    "forehead": "Forehead",
    "left_cheek": "Left cheek",
    "right_cheek": "Right cheek",
    "nose": "Nose",
    "chin": "Chin",
}

MIN_REGION_PIXELS = 400


def region_polygons(landmarks: np.ndarray) -> dict:
    return {name: landmarks[indices].astype(np.int32) for name, indices in REGIONS.items()}


def region_mask(shape: tuple, polygon: np.ndarray) -> np.ndarray:
    """A black image with the region painted white."""
    mask = np.zeros(shape[:2], dtype=np.uint8)
    cv2.fillPoly(mask, [polygon], 255)
    return mask


def extract_regions(image: np.ndarray, landmarks: np.ndarray):
    """Return (masks, polygons, names_of_regions_that_failed)."""
    height, width = image.shape[:2]
    masks, failed = {}, []
    polygons = region_polygons(landmarks)
    for name, polygon in polygons.items():
        outside = ((polygon[:, 0] < 0) | (polygon[:, 0] >= width) |
                   (polygon[:, 1] < 0) | (polygon[:, 1] >= height))
        mask = region_mask(image.shape, polygon)
        if outside.mean() > 0.2 or cv2.countNonZero(mask) < MIN_REGION_PIXELS:
            failed.append(LABELS[name])
        masks[name] = mask
    return masks, polygons, failed
