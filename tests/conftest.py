"""Shared test helpers.

tests/fixtures/astronaut.png is NASA's public-domain portrait of astronaut
Eileen Collins (distributed with scikit-image).
"""
import os
import sys
import tempfile
from pathlib import Path

import cv2
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Tests use a throw-away user database and never send e-mail, whatever .env says.
_TEST_DIR = Path(tempfile.mkdtemp(prefix="faceskin_test_"))
os.environ["FACESKIN_DATABASE_URL"] = "sqlite:///" + (_TEST_DIR / "users.db").as_posix()
os.environ["MAIL_MODE"] = "preview"
os.environ["FACESKIN_SECRET_KEY"] = "test-secret-key-not-for-real-use"

import config  # noqa: E402

config.MAIL_PREVIEW_DIR = _TEST_DIR / "mail_preview"


def sign_in(client, email="member@example.com", verified=True, language="en"):
    """Give a test client a signed-in session (the whole app now needs a verified account)."""
    from app import app
    from extensions import db
    from models import User
    from modules import clock
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        if user is None:
            user = User(email=email, full_name="Test Member", language=language, password_hash="not-a-real-hash",
                        privacy_ack_at=clock.utcnow(), email_verified_at=clock.utcnow() if verified else None)
            db.session.add(user)
            db.session.commit()
        else:                                   # a reused member starts every test with the same settings
            user.language = language
            user.email_verified_at = clock.utcnow() if verified else None
            db.session.commit()
        uid = user.id
    with client.session_transaction() as session:
        session["_user_id"] = str(uid)
        session["_fresh"] = True
    return client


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


@pytest.fixture
def account_env():
    """A clean user database, real clock and an empty mail-preview folder for each test."""
    import shutil
    from app import app
    from extensions import db
    from modules import clock, session_store
    app.config.update(TESTING=True)
    clock.set_offset(__import__("datetime").timedelta(0))
    shutil.rmtree(config.MAIL_PREVIEW_DIR, ignore_errors=True)
    with app.app_context():                      # start empty, even if an earlier test signed a user in
        db.session.remove()
        for table in reversed(db.metadata.sorted_tables):
            db.session.execute(table.delete())
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        for table in reversed(db.metadata.sorted_tables):
            db.session.execute(table.delete())
        db.session.commit()
    clock.set_offset(__import__("datetime").timedelta(0))
    session_store._store.clear()
