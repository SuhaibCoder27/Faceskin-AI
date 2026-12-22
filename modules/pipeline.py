"""The full analysis, from a photo to regions, features and predictions."""
import base64

import cv2
import numpy as np

import config
from modules import (clear_skin_check, face_detection, face_landmarks, face_regions,
                     feature_extraction, image_quality, preprocessing, reliability, skin_mask)
from modules.acne_classifier import acne_model, experimental_v2
from modules.image_loader import load_image
from modules.skin_classifier import skin_type_model

FEATURE_FACE_WIDTH = 512   # every face is scaled to this before measuring
MIN_REGIONS = 3            # at least this many of the five regions need enough clear skin


class RetakeRequired(ValueError):
    """The photo cannot be analysed; the reasons are shown to the user."""

    def __init__(self, reasons: list):
        super().__init__(" ".join(reasons))
        self.reasons = reasons


def analyse(data: bytes, filename: str) -> dict:
    image = load_image(data, filename)

    # 1. Exactly one face
    faces = face_detection.detect_faces(image)
    if not faces:
        raise RetakeRequired(["No face was detected. Use a clear, front-facing photo."])
    if len(faces) > 1:
        raise RetakeRequired([f"{len(faces)} faces were detected. Only one person should be in the photo."])
    face = faces[0]

    if face.box[2] < config.MIN_FACE_WIDTH:
        raise RetakeRequired([
            f"The face is too small: it is {int(face.box[2])} px wide and at least "
            f"{config.MIN_FACE_WIDTH} px is needed to measure skin detail. Move closer to the "
            "camera, or upload the original (full-resolution) photo instead of a reduced copy."])
    if face_detection.yaw_ratio(face) > config.MAX_YAW_RATIO:
        raise RetakeRequired(["The head is turned. Look straight at the camera."])

    # 2. Quality of the face area (the background does not matter)
    tight_face, _, _ = face_detection.crop_face(image, face.box, margin=0.0)
    quality = image_quality.check_quality(tight_face)
    if quality["problems"]:
        raise RetakeRequired(quality["problems"])

    # 3. Level the eyes, crop, and scale to a standard size
    aligned = face_detection.align_face(image, face)
    aligned_faces = face_detection.detect_faces(aligned)
    box = aligned_faces[0].box if aligned_faces else face.box
    crop, _, _ = face_detection.crop_face(aligned, box, margin=0.3)
    scale = FEATURE_FACE_WIDTH / crop.shape[1]
    crop = cv2.resize(crop, (FEATURE_FACE_WIDTH, int(crop.shape[0] * scale)),
                      interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)

    # 4. Landmarks, regions and measurements
    landmarks = face_landmarks.find_landmarks(crop)
    if landmarks is None:
        raise RetakeRequired(["Facial landmarks could not be found. Remove masks or hands and retake."])
    masks, polygons, failed = face_regions.extract_regions(crop, landmarks)
    if failed:
        raise RetakeRequired([f"These regions are not clearly visible: {', '.join(failed)}."])
    corrected = image_quality.correct_lighting(crop)
    # Keep only real skin pixels (no hair, brows, eyes, lips, teeth or background).
    valid, mask_report = skin_mask.refine(crop, landmarks, masks)
    if len(valid) < MIN_REGIONS:
        raise RetakeRequired(["Too little clear skin is visible. Move hair away from the face, remove "
                              "glasses or a mask, and face the light."])
    features = feature_extraction.extract_features(crop, valid, corrected)
    under_eye = _under_eye(crop, landmarks, valid, corrected)
    mask_report.update(under_eye["report"] if under_eye else {})
    unavailable = {name: info["reason"] for name, info in mask_report.items() if not info["available"]}
    measured = {**valid, **(under_eye["masks"] if under_eye else {})}

    # 5. CNN predictions (only if trained models exist)
    model_face, _, _ = face_detection.crop_face(aligned, box, margin=preprocessing.FACE_MARGIN)
    skin_type = skin_type_model.predict(model_face)
    if skin_type.get("available"):
        # Learned from undocumented labels: advice waits for the person's OK.
        skin_type = {**skin_type, "needs_confirmation": True}
    # The acne model has no clear-skin class, so its grade is shown only if a separate,
    # non-neural spot check also finds acne-like spots (see modules/clear_skin_check.py).
    spot_evidence = clear_skin_check.spot_evidence(crop, valid)
    acne = clear_skin_check.apply_gate(acne_model.predict(model_face), spot_evidence)
    if acne.get("available"):
        # Experimental and weak: advice that depends on the grade waits for the person's OK.
        acne = {**acne, "needs_confirmation": True}
    acne_v2 = experimental_v2(model_face, acne, spot_evidence)   # None unless the developer switch is on

    # Face box inside the displayed crop, for drawing the bounding box
    crop_x = max(0, int(box[0] - box[2] * 0.3))
    crop_y = max(0, int(box[1] - box[3] * 0.3))
    display_box = [int((box[0] - crop_x) * scale), int((box[1] - crop_y) * scale),
                   int(box[2] * scale), int(box[3] * scale)]

    return {
        "quality": quality,
        "detector_score": round(face.score * 100, 1),
        "image_width": crop.shape[1],
        "image_height": crop.shape[0],
        "face_box": display_box,
        "polygons": {name: polygon.tolist() for name, polygon in polygons.items()},
        "landmarks": np.round(landmarks[:468:3]).astype(int).tolist(),
        "features": features,
        "under_eye": {k: v for k, v in under_eye.items() if k not in ("masks", "report")} if under_eye else None,
        "mask_report": mask_report,
        "unavailable": unavailable,
        "measured_image": _data_url(skin_mask.measured_preview(crop, measured)),
        "warnings": reliability.region_warnings(crop, valid),
        "skin_type": skin_type,
        "acne": acne,
        "acne_v2_experimental": acne_v2,
        "image": _data_url(crop),
        "corrected_image": _data_url(corrected),
    }


def _under_eye(crop, landmarks, valid, corrected):
    """Measurements of the skin just below each eye. Optional: a failure here never blocks the analysis.

    They are plain image measurements. Nothing here is called a "dark circle": no test has shown that
    these numbers match what a dermatologist would call one.
    """
    under_masks, polygons = face_regions.extract_under_eye(crop, landmarks)
    if not under_masks:
        return None
    # Dark pixels are kept here (lashes and the eye are cut out by landmarks instead).
    masks, report = skin_mask.refine(crop, landmarks, under_masks, small=tuple(under_masks),
                                   reference_masks=valid)
    if not masks:
        return {"polygons": {n: p.tolist() for n, p in polygons.items()}, "features": {},
                "labels": face_regions.UNDER_EYE_LABELS, "masks": {}, "report": report}
    # Measured together with the main regions so "shine" is judged against the person's own skin.
    combined = feature_extraction.extract_features(crop, {**valid, **masks}, corrected)
    return {"polygons": {name: polygon.tolist() for name, polygon in polygons.items()},
            "features": {name: combined[name] for name in masks},
            "labels": face_regions.UNDER_EYE_LABELS, "masks": masks, "report": report}


def _data_url(image_bgr: np.ndarray) -> str:
    """Encode an image so the browser can show it without saving a file."""
    ok, buffer = cv2.imencode(".jpg", image_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise RuntimeError("Image encoding failed")
    return "data:image/jpeg;base64," + base64.b64encode(buffer).decode("ascii")
