"""Tamil, Hindi and Telugu: catalogue coverage, page translation, JavaScript messages and the PDF."""
import json
import re
import zlib

import pytest

import config
from modules import i18n, report_generator

LANGS = ("ta", "hi", "te")
SCRIPT = {"ta": r"[\u0B80-\u0BFF]", "hi": r"[\u0900-\u097F]", "te": r"[\u0C00-\u0C7F]"}

# Every message a user can meet in the account flow: all must exist in every language.
REQUIRED = [
    "Sign in", "Sign out", "Create an account", "My account", "Password", "E-mail address", "Full name",
    "The e-mail or password is not correct.", "Please enter a valid e-mail address.",
    "Password must be at least {n} characters.", "The two passwords do not match.",
    "Too many attempts. Please wait {n} minutes and try again.", "Your profile is saved.",
    "Hello, {name}", "Day {n}", "Today", "This week", "Review my week", "Generate next seven-day plan",
    "It's Day 7 — time to review your wellness plan!", "Hello {name},", "Open your dashboard:",
    "Today is the last day of your seven-day wellness plan.", "Confirm your FaceSkin AI e-mail address",
    "Reset your FaceSkin AI password", "Morning skincare", "Night skincare", "Breakfast", "Lunch", "Dinner",
    "Hydration", "Sleep", "Mid-morning snack", "Evening snack", "Delete my account", "Download report",
    "Monday", "Sunday", "January", "December", "Language", "Home", "Analyse", "Results", "Settings",
    "Please give consent before your photo is processed.", "Medical disclaimer", "Model limitations",
] + i18n.JS_STRINGS


@pytest.mark.parametrize("lang", LANGS)
def test_every_required_message_has_a_translation_in_the_right_script(lang):
    cat = i18n.catalogue(lang)
    missing = [k for k in REQUIRED if k not in cat]
    assert not missing, missing
    wrong = [k for k in REQUIRED if not re.search(SCRIPT[lang], cat[k]) and k not in ("Hello {name},",)]
    assert not wrong, wrong


@pytest.mark.parametrize("lang", LANGS)
def test_placeholders_survive_translation(lang):
    cat = i18n.catalogue(lang)
    bad = [k for k, v in cat.items() if sorted(re.findall(r"\{\w+\}", k)) != sorted(re.findall(r"\{\w+\}", v))]
    assert not bad, bad


@pytest.mark.parametrize("lang", LANGS)
def test_catalogues_do_not_translate_names_or_scientific_terms(lang):
    cat = i18n.catalogue(lang)
    for term in ("FaceSkin AI", "OpenCV", "MediaPipe"):
        assert term in "".join(v for k, v in cat.items() if term in k), term


def test_pattern_and_dynamic_translation():
    assert "5" in i18n.translate_text("5 minutes", "ta") and "நிமிட" in i18n.translate_text("5 minutes", "ta")
    mixed = i18n.translate_text("Breakfast, Lunch", "hi")
    assert "नाश्ता" in mixed and "दोपहर" in mixed
    assert i18n.translate_text("Idli, Sambar", "ta") == "இட்லி, சாம்பார்"        # dish names are written in Tamil letters
    assert i18n.translate_text("Idli, Sambar", "hi") == "इडली, सांभर"
    assert i18n.translate_text("— Hydration", "te").startswith("— ")


def test_pages_switch_language_and_keep_markup(account_env):
    client = account_env.test_client()
    for lang in LANGS:
        client.post("/language", data={"language": lang, "csrf_token": _token(client)})
        page = client.get("/login").get_data(as_text=True)
        assert f'<html lang="{lang}"' in page
        assert re.search(SCRIPT[lang], page)
        assert "<form" in page and 'name="csrf_token"' in page          # markup was not damaged
        meta = re.search(r'name="fs-i18n" content="([^"]+)"', page)
        assert meta and json.loads(meta.group(1).replace("&#34;", '"'))["Unknown error"]


def _token(client):
    return re.search(r'name="csrf-token" content="(\w+)"', client.get("/about").get_data(as_text=True)).group(1)


def test_language_selector_is_in_the_desktop_header_and_the_mobile_menu(account_env):
    from conftest import sign_in
    page = sign_in(account_env.test_client()).get("/").get_data(as_text=True)
    assert 'class="lang-menu"' in page and 'class="lang-row"' in page
    for name in ("English", "தமிழ்", "हिन्दी", "తెలుగు"):
        assert page.count(name) >= 2


def test_upload_errors_are_translated(account_env):
    client = account_env.test_client()
    client.post("/language", data={"language": "ta", "csrf_token": _token(client)})
    r = client.post("/analyse", data={"consent": "no"}, headers={"X-CSRF-Token": _token(client)})
    assert re.search(SCRIPT["ta"], r.get_json()["errors"][0])


# ---------------------------------------------------------------- PDF
def pdf_text_streams(data: bytes) -> bytes:
    out = b""
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        try:
            out += zlib.decompress(m.group(1).strip())
        except Exception:
            try:
                import base64
                out += zlib.decompress(base64.a85decode(m.group(1).strip(), adobe=True)) if False else b""
            except Exception:
                pass
    return out


@pytest.mark.parametrize("lang,font", [("ta", "NotoSansTamil"), ("hi", "NotoSansDevanagari"), ("te", "NotoSansTelugu")])
def test_pdf_embeds_a_font_that_has_the_letters_and_shapes_them(account_env, lang, font):
    from modules import wellness
    from werkzeug.datastructures import MultiDict
    from modules import questionnaire, skincare, diet, exercise, lifestyle
    profile = questionnaire.parse(MultiDict({"age_range": "26-35", "diet_type": "vegetarian", "fitness": "beginner"}))
    pdf = report_generator.create_report(
        analysis=None, routine=skincare.build_routine(None, profile), diet_plan=diet.build_plan(profile, None),
        exercise_plan=exercise.build_plan(profile), guidance=lifestyle.build_guidance(profile),
        wellness=wellness.build(None, profile), lang=lang).getvalue()
    assert pdf.startswith(b"%PDF") and font.encode() in pdf              # the Noto font is embedded
    # The font file really contains the letters used (so none would print as empty boxes).
    from fontTools.ttLib import TTFont
    cmap = TTFont(config.BASE_DIR / "static" / "fonts" / "pdf" / f"{font}-Regular.ttf").getBestCmap()
    sample = "".join(i18n.catalogue(lang)[k] for k in ("Morning skincare", "Night skincare", "Breakfast", "Hydration"))
    lacking = [c for c in sample if ord(c) not in cmap and not c.isspace()]
    assert not lacking, lacking
    # HarfBuzz shaping is switched on for the font (needed for conjuncts and vowel signs).
    from reportlab.pdfbase import pdfmetrics
    assert pdfmetrics.getFont(f"{font}-Regular").shapable is True and pdfmetrics.getFont(f"{font}-Bold").shapable is True
    import uharfbuzz  # noqa: F401


@pytest.mark.parametrize("lang", ("en",) + LANGS)
def test_saved_plan_pdf_in_every_language(account_env, lang):
    from tests.test_accounts import Browser
    from extensions import db
    from models import User, WellnessPlan
    b = Browser(account_env)
    b.register(language=lang)
    b.verify()
    b.questionnaire()
    with account_env.app_context():
        pdf = report_generator.create_saved_plan_report(WellnessPlan.query.first(), User.query.first()).getvalue()
    assert pdf.startswith(b"%PDF") and len(pdf) > 5000
    if lang != "en":
        assert report_generator.FONT_NAMES[lang].encode() in pdf


def test_translation_status_is_documented():
    text = (config.BASE_DIR / "documentation" / "MULTILINGUAL_SUPPORT.md").read_text(encoding="utf-8")
    assert "not been reviewed by native speakers" in text and "Tamil" in text and "Hindi" in text and "Telugu" in text


def test_runtime_pages_have_no_untranslated_sentences_for_sample_users():
    """Renders the real pages (with a photo for half of the users) in English and checks Tamil, Hindi and Telugu."""
    import sys
    from pathlib import Path
    import config
    saved = {k: getattr(config, k) for k in ("MIN_FACE_WIDTH", "BLUR_THRESHOLD", "MAIL_PREVIEW_DIR")}
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    try:
        import audit_runtime_translation as audit        # it relaxes the photo limits for its own sample photo
        left = audit.audit(["ta", "hi", "te"], count=8)
    finally:
        for key, value in saved.items():                 # so other tests still see the real limits
            setattr(config, key, value)
    assert not left, sorted(left)[:10]
