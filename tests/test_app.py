"""The web pages, form handling, security checks and the PDF report."""
import io
import re

import pytest

from app import app
from conftest import png_bytes, sign_in

PAGES = ["/", "/dashboard", "/scanner", "/upload", "/results", "/skincare", "/diet",
         "/exercise", "/lifestyle", "/bmi", "/report", "/about", "/privacy", "/settings"]


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return sign_in(app.test_client())


def token(client) -> str:
    page = client.get("/upload").get_data(as_text=True)
    return re.search(r'name="csrf-token" content="(\w+)"', page).group(1)


def post(client, url, data):
    return client.post(url, data={**data, "csrf_token": token(client)}, follow_redirects=True)


@pytest.mark.parametrize("url", PAGES)
def test_every_page_loads(client, url):
    response = client.get(url)
    assert response.status_code == 200
    assert "Content-Security-Policy" in response.headers


def test_unknown_page_shows_error(client):
    assert client.get("/nope").status_code == 404


def test_post_without_csrf_token_is_refused(client):
    assert client.post("/bmi", data={"age": "20"}).status_code == 400


def test_photo_needs_consent(client, photo):
    response = post(client, "/analyse", {"image": (io.BytesIO(png_bytes(photo)), "a.png")})
    assert response.status_code == 400
    assert "consent" in response.get_json()["errors"][0]


def test_bad_file_is_refused(client):
    response = post(client, "/analyse",
                    {"consent": "yes", "image": (io.BytesIO(b"not an image"), "a.jpg")})
    assert response.status_code == 400


def test_bmi_form(client):
    page = post(client, "/bmi", {"age": "25", "height": "170", "weight": "70"})
    assert "24.2" in page.get_data(as_text=True)


def test_bad_number_shows_message(client):
    page = post(client, "/bmi", {"age": "abc", "height": "170", "weight": "70"})
    assert "Age must be a whole number" in page.get_data(as_text=True)


def test_typed_text_is_not_run_as_html(client):
    page = post(client, "/diet", {"age": "22", "diet_type": "vegan",
                                  "dislikes": "<script>alert(1)</script>"})
    assert "<script>alert(1)</script>" not in page.get_data(as_text=True)


def test_tamil_menu(client):
    page = post(client, "/settings", {"language": "ta"})
    assert "அமைப்புகள்" in page.get_data(as_text=True)


def test_whole_journey(client, photo, small_face_allowed, no_models):
    response = post(client, "/analyse",
                    {"consent": "yes", "image": (io.BytesIO(png_bytes(photo)), "a.png")})
    assert response.get_json() == {"redirect": "/results"}
    results = client.get("/results").get_data(as_text=True)
    assert "Skin type model not available" in results
    assert "region-forehead" in results

    post(client, "/skincare", {"skin_type": "oily", "acne_level": "mild", "sensitivity": "yes"})
    post(client, "/diet", {"age": "22", "diet_type": "vegetarian", "allergies": "peanut"})
    post(client, "/exercise", {"age": "22", "height": "170", "weight": "65", "minutes": "30",
                               "activity_level": "moderate", "experience": "beginner",
                               "fitness_goal": "general"})
    post(client, "/lifestyle", {"sleep_hours": "6", "stress_level": "high"})
    for url in ("/dashboard", "/skincare", "/diet", "/exercise", "/lifestyle", "/report"):
        assert client.get(url).status_code == 200

    for include_photo in ({}, {"include_photo": "yes"}):
        pdf = post(client, "/report/download", include_photo)
        assert pdf.mimetype == "application/pdf"
        assert pdf.data.startswith(b"%PDF")
        assert (b"/Subtype /Image" in pdf.data) == bool(include_photo)

    post(client, "/delete-data", {})
    assert "No results yet" in client.get("/results").get_data(as_text=True)


def test_report_contains_model_results(client, photo, small_face_allowed, monkeypatch):
    """The predictions are stand-ins here; only the report wording is tested."""
    from modules.acne_classifier import acne_model
    from modules.skin_classifier import skin_type_model
    skin = {"available": True, "label": "oily", "confidence": 88.0, "uncertain": False,
            "probabilities": {"oily": 88.0, "dry": 12.0}, "notes": ["Skin note here."]}
    acne = {"available": True, "label": "very_severe", "confidence": 41.0, "uncertain": True,
            "probabilities": {"very_severe": 41.0, "severe": 39.0}, "notes": []}
    monkeypatch.setattr(skin_type_model, "predict", lambda face: skin)
    monkeypatch.setattr(acne_model, "predict", lambda face: acne)
    # the portrait has no acne, so pretend the separate spot check found spots; the gate
    # itself is tested in test_clear_skin_and_audit.py
    monkeypatch.setattr("modules.clear_skin_check.spot_evidence",
                        lambda *a: {"spots": 9, "needed": 3, "evidence": True})
    monkeypatch.setattr("reportlab.rl_config.pageCompression", 0)
    monkeypatch.setattr("reportlab.rl_config.useA85", 0)

    post(client, "/analyse", {"consent": "yes", "image": (io.BytesIO(png_bytes(photo)), "a.png")})
    assert "Skin note here." in client.get("/results").get_data(as_text=True)
    post(client, "/skincare", {"skin_ai": "accept"})   # advice uses a result only once accepted
    pdf = post(client, "/report/download", {}).data
    assert b"Oily" in pdf and b"model confidence 88.0%" in pdf
    assert b"Uncertain" in pdf and b"Skin note here." in pdf
    assert b"oily \\(model prediction\\)" in pdf     # routine follows the confident result
