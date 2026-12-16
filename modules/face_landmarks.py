"""478 facial landmarks using MediaPipe Face Landmarker."""
import atexit
import threading
from functools import lru_cache

import cv2
import numpy as np

import config
from modules.face_detection import ModelMissingError

_lock = threading.Lock()


@lru_cache(maxsize=1)
def _landmarker():
    if not config.LANDMARK_MODEL.exists():
        raise ModelMissingError(
            "Face landmark model is missing. Run: python scripts/download_models.py"
        )
    # Imported here because MediaPipe takes a few seconds to load.
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    options = vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(
            model_asset_buffer=config.LANDMARK_MODEL.read_bytes()),
        num_faces=1,
    )
    landmarker = vision.FaceLandmarker.create_from_options(options)
    atexit.register(landmarker.close)   # close cleanly when the program ends
    return mp, landmarker


def warm_up() -> None:
    """Load MediaPipe in advance (the first import takes several seconds)."""
    with _lock:
        _landmarker()


def find_landmarks(image_bgr: np.ndarray):
    """Return an (N, 2) array of pixel coordinates, or None if not found."""
    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    with _lock:
        mp, landmarker = _landmarker()
        result = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    if not result.face_landmarks:
        return None
    height, width = image_bgr.shape[:2]
    return np.array([[p.x * width, p.y * height] for p in result.face_landmarks[0]],
                    dtype=np.float32)
