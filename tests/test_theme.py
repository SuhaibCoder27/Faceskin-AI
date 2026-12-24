"""Yellow, black and white theme: palette, WCAG AA contrast of the colour pairs, e-mail and PDF colours."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "static" / "css" / "fs.css").read_text(encoding="utf-8")


def tokens(block_start):
    block = CSS[CSS.index(block_start):]
    block = block[:block.index("}")]
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", block))


LIGHT, DARK = tokens(":root {"), tokens(':root[data-theme="dark"] {')


def luminance(hex_colour):
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in channels]
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + .05) / (lo + .05)


def test_the_palette_is_the_approved_one():
    assert LIGHT["c-accent"].lower() == "#facc15" and LIGHT["c-accent-hover"].lower() == "#eab308"
    assert LIGHT["c-text"].lower() == "#141414" and LIGHT["c-bg"].lower() == "#ffffff"
    assert LIGHT["c-bg-alt"].lower() == "#fff9e5" and LIGHT["c-muted"].lower() == "#525252" and LIGHT["c-line"].lower() == "#e5e5e5"
    assert DARK["c-bg"].lower() in ("#0a0a0a", "#141414") and DARK["c-text"].lower() == "#ffffff" and DARK["c-accent"].lower() == "#facc15"


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_every_text_and_button_pair_meets_wcag_aa(theme):
    t = {**LIGHT, **(DARK if theme == "dark" else {})}
    pairs = {
        "body text": ("c-text", "c-bg"), "secondary text": ("c-muted", "c-bg"), "text on soft panel": ("c-text", "c-bg-alt"),
        "secondary text on soft panel": ("c-muted", "c-bg-alt"), "text on card": ("c-text", "c-surface"),
        "link / eyebrow": ("c-accent-strong", "c-bg"), "yellow button": ("c-on-accent", "c-accent"),
        "yellow button hover": ("c-on-accent", "c-accent-hover"), "black button": ("c-on-ink", "c-ink"),
        "warning note": ("c-warn-text", "c-warn-bg"), "focus ring": ("c-focus", "c-bg"),
    }
    for name, (fg, bg) in pairs.items():
        need = 3 if name == "focus ring" else 4.5
        assert contrast(t[fg], t[bg]) >= need, (theme, name, round(contrast(t[fg], t[bg]), 2))


def test_buttons_never_use_white_text_on_yellow():
    assert LIGHT["c-on-accent"].lower() == "#141414" and DARK["c-on-accent"].lower() == "#141414"
    btn = re.search(r"\.btn \{[^}]*\}", CSS).group(0)
    assert "background: var(--c-accent)" in btn and "color: var(--c-on-accent)" in btn
    assert re.search(r"\.btn-quiet \{[^}]*background: var\(--c-ink\)[^}]*color: var\(--c-on-ink\)", CSS)


def test_no_sage_or_ivory_colour_is_left_in_the_app():
    old = ("527563", "3f5c4d", "4f7560", "3d5d4c", "f8f7f4", "f8f6f1", "e4eae3", "dcc3b0", "222c28", "0f766e", "8fb9a3", "121917")
    for folder in ("static", "templates", "modules"):
        for path in (ROOT / folder).rglob("*"):
            if path.suffix in (".css", ".html", ".js", ".svg", ".py"):
                text = path.read_text(encoding="utf-8", errors="ignore").lower()
                assert not [c for c in old if c in text], (path.name, [c for c in old if c in text])


def test_email_templates_use_the_new_palette_in_every_language():
    from modules import mailer
    for lang in ("en", "ta", "hi", "te"):
        for kind in ("verify", "reset", "day7"):
            _, text, html = mailer.render(kind, lang, name="Asha", link="http://127.0.0.1:5000/x", unsubscribe="http://127.0.0.1:5000/u")
            assert "#facc15" in html and "#141414" in html and "#fff9e5" in html, (kind, lang)
            assert 'color:#141414;text-decoration:none">' in html                # black text on the yellow button
            assert "viewport" in html and text.strip()                           # still mobile friendly, plain text kept


def test_pdf_uses_black_yellow_and_white():
    from modules import report_generator as r
    assert r.YELLOW.hexval().lower() == "0xfacc15" and r.BLACK.hexval().lower() == "0x141414" and r.SOFT.hexval().lower() == "0xfff9e5"
    assert r.H2.textColor == r.BLACK and r.TITLE.textColor.hexval().lower() == "0xffffff"


def test_logo_and_favicon_are_yellow_and_black():
    svg = (ROOT / "static" / "icons" / "logo.svg").read_text()
    assert "#facc15" in svg and "#141414" in svg


@pytest.mark.parametrize("selector", [".plan-layout", ".split", ".grid-2", ".grid-3"])
def test_single_column_grids_cannot_be_stretched_by_wide_content(selector):
    """A bare `1fr` track grows to its widest child (a table, a long Tamil word), which pushed the page
    sideways on phones. The base (mobile) rule must use minmax(0, 1fr) and let children shrink."""
    rule = re.search(r"^(?:\.grid-2, )?" + re.escape(selector) + r"(?:, \.grid-3)? \{([^}]*)\}", CSS, re.M).group(1)
    assert "grid-template-columns: minmax(0, 1fr)" in rule
    assert re.search(r"(?:\.grid-2 > \*, )?" + re.escape(selector) + r" > \*(?:, \.grid-3 > \*)? \{[^}]*min-width: 0", CSS)


def test_timeline_and_meal_columns_can_shrink():
    assert "grid-template-columns: 4rem minmax(0, 1fr)" in CSS
    assert "grid-template-columns: 10rem minmax(0, 1fr)" in CSS
