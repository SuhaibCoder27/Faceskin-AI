"""Shared test helpers.

tests/fixtures/astronaut.png is NASA's public-domain portrait of astronaut
Eileen Collins (distributed with scikit-image).
"""
import sys
from pathlib import Path

import cv2
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config  # noqa: E402


def png_bytes(image) -> bytes:
    return cv2.imencode(".png", image)[1].tobytes()


@pytest.fixture(scope="session")
def photo():
    return cv2.imread(str(ROOT / "tests" / "fixtures" / "astronaut.png"))


@pytest.fixture
def small_face_allowed(monkeypatch):
    """The test face is only about 90 px wide, so relax two limits for tests."""
    monkeypatch.setattr(config, "MIN_FACE_WIDTH", 60)
    monkeypatch.setattr(config, "BLUR_THRESHOLD", 5.0)


@pytest.fixture
def no_models(monkeypatch, tmp_path):
    """Behave as if no CNN has been trained, whatever is in models/."""
    from modules.acne_classifier import acne_model
    from modules.skin_classifier import skin_type_model
    monkeypatch.setattr(skin_type_model, "folder", tmp_path)
    monkeypatch.setattr(acne_model, "folder", tmp_path)
