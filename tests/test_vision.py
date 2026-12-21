"""Image loading, quality checks, features and the full OpenCV pipeline."""
import cv2
import numpy as np
import pytest

import config
from conftest import png_bytes
from modules import feature_extraction, image_quality, pipeline
from modules.classifier_base import interpret
from modules.image_loader import ImageError, load_image


def test_rejects_wrong_extension():
    with pytest.raises(ImageError):
        load_image(b"hello", "notes.txt")


def test_rejects_text_renamed_as_image():
    with pytest.raises(ImageError):
        load_image(b"<script>alert(1)</script>", "photo.jpg")


def test_large_image_is_resized():
    data = png_bytes(np.zeros((2000, 3000, 3), np.uint8))
    assert max(load_image(data, "big.png").shape[:2]) == 1280


def test_quality_flags_dark_bright_and_blur():
    dark = image_quality.check_quality(np.full((300, 300, 3), 10, np.uint8))
    bright = image_quality.check_quality(np.full((300, 300, 3), 250, np.uint8))
    assert any("dark" in p for p in dark["problems"])
    assert any("bright" in p for p in bright["problems"])
    assert any("blurry" in p for p in dark["problems"])


def test_lighting_correction_keeps_size(photo):
    assert image_quality.correct_lighting(photo).shape == photo.shape


def test_lbp_of_flat_image_is_all_ones():
    codes = feature_extraction.local_binary_pattern(np.full((8, 8), 100, np.uint8))
    assert (codes == 255).all()


def test_redness_is_higher_for_a_redder_patch():
    mask = np.full((40, 40), 255, np.uint8)
    def redness(colour):
        image = np.full((40, 40, 3), colour, np.uint8)
        return feature_extraction.extract_features(image, {"x": mask}, image)["x"]["redness"]
    assert redness((90, 90, 200)) > redness((120, 150, 180))


def test_low_confidence_is_marked_uncertain():
    assert interpret([0.4, 0.35, 0.25], ["dry", "normal", "oily"])["uncertain"]
    assert not interpret([0.9, 0.05, 0.05], ["dry", "normal", "oily"])["uncertain"]


def test_no_face_is_rejected():
    noise = np.random.default_rng(1).integers(0, 255, (480, 640, 3), np.uint8)
    with pytest.raises(pipeline.RetakeRequired, match="No face"):
        pipeline.analyse(png_bytes(noise), "noise.png")


def test_two_faces_are_rejected(photo):
    with pytest.raises(pipeline.RetakeRequired, match="faces"):
        pipeline.analyse(png_bytes(np.hstack([photo, photo])), "two.png")


def test_small_face_is_rejected(photo):
    with pytest.raises(pipeline.RetakeRequired, match="too small"):
        pipeline.analyse(png_bytes(photo), "astronaut.png")


def test_blurred_face_is_rejected(photo, monkeypatch):
    monkeypatch.setattr(config, "MIN_FACE_WIDTH", 60)   # keep the real blur limit
    blurred = cv2.GaussianBlur(photo, (0, 0), 4)
    with pytest.raises(pipeline.RetakeRequired, match="blurry"):
        pipeline.analyse(png_bytes(blurred), "blur.png")


def test_full_analysis_without_models(photo, small_face_allowed, no_models):
    result = pipeline.analyse(png_bytes(photo), "astronaut.png")
    # Skin masking (modules/skin_mask.py): this photo has a fringe over most of the forehead, so the forehead
    # is reported as unavailable instead of being measured on hair. The five regions are still all drawn.
    assert set(result["features"]) == {"left_cheek", "right_cheek", "nose", "chin"}
    assert set(result["unavailable"]) == {"forehead"}
    assert set(result["polygons"]) == {"forehead", "left_cheek", "right_cheek", "nose", "chin"}
    assert result["image"].startswith("data:image/jpeg;base64,")
    assert result["skin_type"] == {"available": False, "message": "Skin type model not available"}
    assert result["acne"]["available"] is False
    # The person's left cheek is on the right side of the photo.
    centre = lambda name: np.mean([p[0] for p in result["polygons"][name]])
    assert centre("left_cheek") > centre("right_cheek")


def _painted_face():
    """Flat skin-coloured picture with three square regions (tests the maths only)."""
    image = np.full((100, 300, 3), (120, 150, 200), np.uint8)
    masks = {}
    for i, name in enumerate(("left_cheek", "right_cheek", "chin")):
        masks[name] = np.zeros((100, 300), np.uint8)
        masks[name][20:80, i * 100 + 20:i * 100 + 80] = 255
    return image, masks


def test_even_skin_gives_no_reliability_warning():
    from modules import reliability
    assert reliability.region_warnings(*_painted_face()) == []


def test_covered_region_and_side_lighting_are_reported():
    from modules import reliability
    image, masks = _painted_face()
    image[:, 200:] = (60, 60, 60)                 # grey cloth over the chin region
    assert any("Chin" in w for w in reliability.region_warnings(image, masks))
    image, masks = _painted_face()
    image[:, :100] = (60, 75, 100)                # one cheek in shadow
    assert any("one side" in w for w in reliability.region_warnings(image, masks))


def test_shine_measure_responds_to_a_highlight():
    from modules import feature_extraction
    image, masks = _painted_face()
    plain = feature_extraction.extract_features(image, masks, image)
    image[30:50, 30:50] = (245, 248, 250)
    shiny = feature_extraction.extract_features(image, masks, image)
    assert plain["left_cheek"]["shine"] == 0 and shiny["left_cheek"]["shine"] > 5
