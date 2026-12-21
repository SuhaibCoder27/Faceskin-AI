"""Skin masking: hair, eyes, lips are left out; thin regions are 'unavailable'; works across skin tones."""
import cv2
import numpy as np
import pytest

from modules import face_detection, face_landmarks, face_regions, feature_extraction, image_quality, skin_mask


@pytest.fixture(scope="module")
def face():
    """The test portrait prepared like the app does: aligned, cropped, 512 px wide, with landmarks."""
    image = cv2.imread("tests/fixtures/astronaut.png")
    found = face_detection.detect_faces(image)[0]
    aligned = face_detection.align_face(image, found)
    box = (face_detection.detect_faces(aligned) or [found])[0].box
    crop, _, _ = face_detection.crop_face(aligned, box, margin=0.3)
    crop = cv2.resize(crop, (512, int(crop.shape[0] * 512 / crop.shape[1])))
    landmarks = face_landmarks.find_landmarks(crop)
    masks, _, failed = face_regions.extract_regions(crop, landmarks)
    assert not failed
    return crop, landmarks, masks


def test_eyes_brows_lips_and_background_are_never_valid(face):
    crop, landmarks, masks = face
    valid, _ = skin_mask.refine(crop, landmarks, masks)
    union = np.zeros(crop.shape[:2], bool)
    for mask in valid.values():
        union |= mask > 0
    excluded = skin_mask.geometric_exclusion(crop.shape, landmarks) > 0
    assert not (union & excluded).any()
    for indices in (skin_mask.LEFT_EYE, skin_mask.RIGHT_EYE, skin_mask.LIPS_OUTER):
        inside = np.zeros(crop.shape[:2], np.uint8)
        cv2.fillPoly(inside, [landmarks[indices].astype(np.int32)], 255)
        assert not (union & (inside > 0)).any()


def test_hair_over_part_of_a_region_is_removed_not_measured(face):
    """Black hair painted over the top third of the left cheek (a stand-in for hair on any region)."""
    crop, landmarks, masks = face
    painted, region = crop.copy(), masks["left_cheek"]
    rows = np.where(region.any(axis=1))[0]
    area = region.copy()
    area[rows[0] + int(0.3 * (rows[-1] - rows[0])):] = 0
    painted[area > 0] = (22, 18, 16)
    valid, _ = skin_mask.refine(painted, landmarks, masks)
    hair_left = ((valid["left_cheek"] > 0) & (area > 0)).sum() / (area > 0).sum()
    assert hair_left < 0.05, "black hair pixels stayed in the mask"
    light = image_quality.correct_lighting
    clean = feature_extraction.extract_features(crop, valid, light(crop))["left_cheek"]
    old = feature_extraction.extract_features(painted, masks, light(painted))["left_cheek"]
    new = feature_extraction.extract_features(painted, valid, light(painted))["left_cheek"]
    assert abs(new["brightness"] - clean["brightness"]) < 3 < abs(old["brightness"] - clean["brightness"])


def test_region_without_enough_skin_is_unavailable_with_a_reason(face):
    crop, landmarks, masks = face
    painted = crop.copy()
    painted[masks["forehead"] > 0] = (40, 60, 80)         # hair over the whole forehead
    valid, report = skin_mask.refine(painted, landmarks, masks)
    assert "forehead" not in valid
    assert report["forehead"]["available"] is False and "Hair" in report["forehead"]["reason"]
    assert all(name in valid for name in ("left_cheek", "right_cheek", "nose", "chin"))


def test_no_reference_skin_means_nothing_is_measured(face):
    crop, landmarks, masks = face
    only_forehead = {"forehead": masks["forehead"]}       # no cheeks, nose or chin to learn the skin colour from
    valid, report = skin_mask.refine(crop, landmarks, only_forehead)
    assert valid == {} and report["forehead"]["available"] is False


@pytest.mark.parametrize("lightness,blue_shift,red_shift", [(1.0, 0, 0), (0.75, 4, 3), (0.55, 8, 6), (0.40, 10, 8), (0.30, 6, 10)])
def test_same_rule_keeps_cheeks_nose_and_chin_for_light_and_dark_skin(face, lightness, blue_shift, red_shift):
    """The whole picture is moved towards darker, warmer tones; the person's own skin is the reference."""
    crop, landmarks, masks = face
    lab = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[:, :, 0] *= lightness
    lab[:, :, 1] += red_shift
    lab[:, :, 2] += blue_shift
    tone = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    valid, report = skin_mask.refine(tone, landmarks, masks)
    for name in ("left_cheek", "right_cheek", "nose", "chin"):
        assert report[name]["available"], (lightness, name, report[name])
        assert report[name]["valid_percent"] > 75, (lightness, name, report[name])


def test_brighter_and_redder_skin_is_kept_because_that_is_what_is_measured(face):
    crop, landmarks, masks = face
    lab = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).astype(np.float32)
    row, col = [int(v) for v in np.mean(np.argwhere(masks["left_cheek"] > 0), axis=0)]
    spot = np.zeros(crop.shape[:2], np.uint8)
    cv2.circle(spot, (col, row), 6, 255, -1)
    shine = np.zeros(crop.shape[:2], np.uint8)
    cv2.circle(shine, (col + 30, row), 6, 255, -1)
    lab[spot > 0, 1] += 14                                   # redder skin, like a spot or flush
    lab[shine > 0, 0] += 30                                  # lighter skin, like a highlight
    marked = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    valid, _ = skin_mask.refine(marked, landmarks, masks)
    assert valid["left_cheek"][row, col] > 0
    assert valid["left_cheek"][row, col + 30] > 0


def test_measured_preview_dims_only_unmeasured_pixels(face):
    crop, landmarks, masks = face
    valid, _ = skin_mask.refine(crop, landmarks, masks)
    preview = skin_mask.measured_preview(crop, valid)
    keep = np.zeros(crop.shape[:2], bool)
    for mask in valid.values():
        keep |= mask > 0
    assert (preview[keep] == crop[keep]).all() and (preview[~keep] != crop[~keep]).any()
