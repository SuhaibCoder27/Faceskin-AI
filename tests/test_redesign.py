"""Checks for the redesigned front end: assets, attribution, accessibility basics and design tokens."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
TEMPLATES = ROOT / "templates"
CSS = (STATIC / "css" / "fs.css").read_text(encoding="utf-8")


def _tokens(block: str) -> dict:
    return dict(re.findall(r"--(c-[\w-]+):\s*(#[0-9a-fA-F]{6})", block))


def _luminance(hex_colour: str) -> float:
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


LIGHT = _tokens(CSS.split(":root[data-theme=\"dark\"]")[0])
DARK = {**LIGHT, **_tokens(CSS.split(":root[data-theme=\"dark\"]")[1].split("}")[0])}


@pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
def test_text_colours_meet_wcag_aa(theme):
    for fg, bg in (("c-text", "c-bg"), ("c-muted", "c-bg"), ("c-muted", "c-bg-alt"), ("c-accent-strong", "c-bg"),
                   ("c-on-accent", "c-accent"), ("c-text", "c-surface"), ("c-warn-text", "c-sand-soft")):
        assert _contrast(theme[fg], theme[bg]) >= 4.5, (fg, bg, _contrast(theme[fg], theme[bg]))


def test_design_tokens_are_defined():
    for token in ("--c-bg", "--c-accent", "--font-serif", "--font-sans", "--s-4", "--r-md", "--shadow-soft", "--t-base"):
        assert token in CSS
    assert "#ffffff" in CSS.lower() and "#facc15" in CSS.lower() and "#141414" in CSS.lower()      # yellow, black and white theme


def test_reduced_motion_and_print_rules_exist():
    assert "prefers-reduced-motion: reduce" in CSS and "@media print" in CSS


def test_every_static_file_used_by_templates_exists():
    missing = []
    for template in list(TEMPLATES.rglob("*.html")):
        text = template.read_text(encoding="utf-8")
        for name in re.findall(r"filename='([^']+)'", text):
            if "~" in name or "{" in name:
                continue
            if not (STATIC / name).exists():
                missing.append((template.name, name))
    assert not missing, missing


def test_photo_macro_files_exist_and_are_credited():
    used = set()
    for template in TEMPLATES.rglob("*.html"):
        used |= set(re.findall(r"ui\.photo\('([^']+)'", template.read_text(encoding="utf-8")))
    assert used, "expected photographs to be used"
    about = (TEMPLATES / "about.html").read_text(encoding="utf-8")
    credits = (ROOT / "documentation" / "VISUAL_ASSETS.md").read_text(encoding="utf-8")
    for photo in used:
        assert (STATIC / "img" / "photos" / photo).exists(), photo
        assert photo in about and photo in credits, f"{photo} has no attribution"


def test_photos_are_webp_and_small():
    for photo in (STATIC / "img" / "photos").iterdir():
        assert photo.suffix == ".webp" and photo.stat().st_size < 400_000, photo.name


def test_icon_symbols_used_exist_in_sprite():
    sprite = (STATIC / "img" / "sprite.svg").read_text(encoding="utf-8")
    ids = set(re.findall(r'<symbol id="(i-[\w-]+)"', sprite))
    used = set()
    for template in TEMPLATES.rglob("*.html"):
        text = template.read_text(encoding="utf-8")
        used |= {f"i-{n}" for n in re.findall(r"ui\.icon\('([\w-]+)'", text)}
        used |= set(re.findall(r"#(i-[\w-]+)", text))
    used |= {f"i-{n}" for n in ("sun", "moon") if False}
    assert used <= ids, used - ids


def test_no_external_urls_or_inline_scripts_in_templates():
    for template in TEMPLATES.rglob("*.html"):
        text = template.read_text(encoding="utf-8")
        assert not re.search(r'(src|href)="https?://', text.replace("rel=\"noopener\"", "")) or template.name == "about.html", template.name
        for tag in re.findall(r"<script[^>]*>", text):
            assert "src=" in tag or "application/json" in tag, (template.name, tag)


def test_bootstrap_is_gone():
    assert not (STATIC / "vendor" / "bootstrap.min.css").exists()
    for template in TEMPLATES.rglob("*.html"):
        assert "bootstrap" not in template.read_text(encoding="utf-8").lower(), template.name


# ---- rendered pages ----
@pytest.fixture
def client():
    from app import app
    app.config["TESTING"] = True
    with app.test_client() as c:
        from conftest import sign_in
        yield sign_in(c)


def test_header_and_skip_link_on_every_page(client):
    for url in ("/", "/upload", "/scanner", "/questions", "/skincare", "/diet", "/exercise", "/lifestyle", "/bmi", "/about", "/privacy"):
        page = client.get(url).get_data(as_text=True)
        assert 'class="skip-link"' in page and 'class="site-header"' in page and 'id="content"' in page, url
        assert page.count("<h1") == 1, f"{url} should have exactly one h1"


def test_questionnaire_is_five_steps_and_still_one_form(client):
    page = client.get("/questions").get_data(as_text=True)
    assert page.count('class="wizard-step') == 5 and len(__import__("re").findall(r'<form(?![^>]*/(?:language|logout))', page)) == 1   # the two language switchers and the sign-out button are separate forms
    for field in ("age_range", "diet_type", "skin_feel", "tight_after_wash", "wake", "sleep"):
        assert f'name="{field}"' in page, field


def test_scanner_page_is_honest_about_status(client):
    page = client.get("/upload").get_data(as_text=True)
    assert 'role="status"' in page and 'data-step="analyse"' in page
    assert "Sending the photo" in page and "Checking quality and analysing" in page


def test_photo_alt_text_present(client):
    page = client.get("/").get_data(as_text=True)
    for tag in re.findall(r"<img [^>]+>", page):
        assert re.search(r'alt="[^"]+"', tag), tag
