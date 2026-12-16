"""Face detection with OpenCV's DNN module (YuNet model)."""
import threading
from dataclasses import dataclass
from functools import lru_cache

import cv2
import numpy as np

import config


@dataclass
class Face:
    box: tuple            # (x, y, width, height)
    score: float          # detector confidence, 0 to 1
    right_eye: np.ndarray   # the person's right eye (left side of the photo)
    left_eye: np.ndarray
    nose: np.ndarray


class ModelMissingError(RuntimeError):
    pass


# The detector keeps internal state, so only one request may use it at a time.
_lock = threading.Lock()


@lru_cache(maxsize=1)
def _detector():
    if not config.YUNET_MODEL.exists():
        raise ModelMissingError(
            "Face detection model is missing. Run: python scripts/download_models.py"
        )
    # The model is loaded from bytes so that long or unusual Windows paths work.
    buffer = np.frombuffer(config.YUNET_MODEL.read_bytes(), dtype=np.uint8)
    return cv2.FaceDetectorYN.create(
        "onnx", buffer, np.empty(0, dtype=np.uint8), (320, 320),
        config.FACE_SCORE_THRESHOLD, 0.3, 50,
    )


def detect_faces(image: np.ndarray) -> list:
    """Return every face found in a BGR image, largest first."""
    # YuNet works best when faces are not huge, so detect on a smaller copy.
    height, width = image.shape[:2]
    scale = min(1.0, 640 / max(height, width))
    small = cv2.resize(image, (int(width * scale), int(height * scale)))

    with _lock:
        detector = _detector()
        detector.setInputSize((small.shape[1], small.shape[0]))
        _, rows = detector.detect(small)

    faces = []
    for row in rows if rows is not None else []:
        values = row[:14] / scale
        faces.append(Face(
            box=tuple(int(v) for v in values[:4]),
            score=float(row[14]),
            right_eye=values[4:6],
            left_eye=values[6:8],
            nose=values[8:10],
        ))
    return sorted(faces, key=lambda f: f.box[2] * f.box[3], reverse=True)


def align_face(image: np.ndarray, face: Face) -> np.ndarray:
    """Rotate the whole photo so that the two eyes are level."""
    dx, dy = face.left_eye - face.right_eye
    angle = float(np.degrees(np.arctan2(dy, dx)))
    if abs(angle) < 1:
        return image
    centre = (face.right_eye + face.left_eye) / 2
    matrix = cv2.getRotationMatrix2D((float(centre[0]), float(centre[1])), angle, 1.0)
    height, width = image.shape[:2]
    return cv2.warpAffine(image, matrix, (width, height),
                          flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def yaw_ratio(face: Face) -> float:
    """How far the head is turned: 0 means looking straight at the camera."""
    eye_distance = np.linalg.norm(face.left_eye - face.right_eye)
    if eye_distance == 0:
        return 1.0
    middle_x = (face.left_eye[0] + face.right_eye[0]) / 2
    return float(abs(face.nose[0] - middle_x) / eye_distance)


def crop_face(image: np.ndarray, box: tuple, margin: float = 0.2):
    """Cut out the face with a margin. Returns (crop, x_offset, y_offset)."""
    x, y, w, h = box
    x0, y0 = max(0, int(x - w * margin)), max(0, int(y - h * margin))
    x1 = min(image.shape[1], int(x + w * (1 + margin)))
    y1 = min(image.shape[0], int(y + h * (1 + margin)))
    return image[y0:y1, x0:x1], x0, y0
