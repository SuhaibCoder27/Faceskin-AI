"""Image preparation for the CNNs.

Training (scripts and Colab notebooks) and the web app both call these
functions, so a model sees images prepared in the same way in both places.
Pixel scaling is a layer inside each model, so arrays here stay 0 to 255.
"""
import cv2
import numpy as np

from modules import face_detection

IMAGE_SIZE = 224
FACE_MARGIN = 0.15

# Saved next to every trained model (metadata.json and preprocessing.json) and checked when
# the app loads it. If this changes, models trained earlier are refused, not silently misused.
CONFIG = {
    "colour_order": "RGB",
    "resize": "cv2.INTER_AREA, whole picture squeezed to a square (no padding)",
    "dtype": "float32 in the range 0-255 (pixel scaling is a layer inside the model)",
    "image_size": IMAGE_SIZE,
}


def face_for_model(image_bgr: np.ndarray, face=None):
    """Level the eyes and cut out the face. Returns None if no face is found."""
    if face is None:
        faces = face_detection.detect_faces(image_bgr)
        if not faces:
            return None
        face = faces[0]
    aligned = face_detection.align_face(image_bgr, face)
    found = face_detection.detect_faces(aligned)
    box = found[0].box if found else face.box
    crop, _, _ = face_detection.crop_face(aligned, box, margin=FACE_MARGIN)
    return crop


def to_model_input(face_bgr: np.ndarray, size: int = IMAGE_SIZE) -> np.ndarray:
    """BGR picture -> RGB array of shape (size, size, 3), type uint8."""
    rgb = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2RGB)
    return cv2.resize(rgb, (size, size), interpolation=cv2.INTER_AREA)
