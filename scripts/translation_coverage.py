"""Report how much of the English text has a Tamil, Hindi and Telugu translation.

    python scripts/translation_coverage.py     (run scripts/harvest_strings.py first)
Strings that never need translating (numbers with units, dish and ingredient names, photo credits, names)
are counted separately so the percentages mean something.
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from modules import i18n  # noqa: E402

NEVER = re.compile(r"^[\d\s.,/()%:+\-–—·→]*(kcal|g|mg|min|minutes|cm|kg|MB|AM|PM)?[\s·.]*$|^[\w .,'/&-]*\.(jpg|jpeg|png|webp|JPG)$|^https?://|^/\w|^[A-Za-z]+/[A-Za-z_]+$|^[\w.+-]+@[\w.-]+$|^(CC BY|GL |Fibre|Protein|Carbohydrate|Fat|Sugar)")


def foods():
    out = set()
    for row in csv.DictReader(open(ROOT / "data" / "food_data.csv", encoding="utf-8")):
        out.update(v for v in row.values() if v)
    return out


def classify(strings):
    dishes = foods()
    need, skip = [], []
    for s in strings:
        base = re.sub(r"^[—·]\s*", "", s)
        parts = [p.strip() for p in re.split(r",\s*", base)]
        if NEVER.search(base) or base in dishes or all(p in dishes or NEVER.search(p) for p in parts):
            skip.append(s)
        else:
            need.append(s)
    return need, skip


KEEP = {"Tech", "WebP", "FoodData", "Central", "SIL", "Open", "Font", "License", "Wikimedia", "Commons", "Creative", "Playfair", "Display", "Manrope", "non", "comedogenic", "Language", "macro", "Legacy", "ACNE", "FaceSkin", "kcal", "SPF", "PDF", "WHO", "UTC", "BMI", "OpenCV", "Surya", "Namaskar", "Tadasana", "Vrikshasana", "Balasana", "PA", "URL", "MB", "JPG", "PNG", "WEBP"}


def fully(text, lang):
    """True when no English word of 3+ letters is left after translating (names and units excepted)."""
    out = i18n.translate_text(text, lang)
    return out != text and not [w for w in re.findall(r"[A-Za-z]{3,}", out) if w not in KEEP]


def main():
    src = json.loads((ROOT / "documentation" / "i18n" / "source_strings.json").read_text(encoding="utf-8"))
    groups = {"visible page text": src["pages"], "recommendation data": src["data"], "messages in code": src["code"]}
    report = {}
    for name, strings in groups.items():
        need, skip = classify(strings)
        row = {"strings": len(strings), "never translated (numbers, dish names, credits)": len(skip), "need translation": len(need)}
        for lang in ("ta", "hi", "te"):
            done = [s for s in need if i18n.translate_text(s, lang) != s]
            whole = [s for s in need if fully(s, lang)]
            row[lang] = (f"{len(whole)} / {len(need)} fully translated ({100 * len(whole) // max(1, len(need))}%); "
                         f"{len(done) - len(whole)} partly")
            row["missing_" + lang] = [s for s in need if not fully(s, lang)]       # untranslated or only partly translated
        report[name] = row
    out = ROOT / "documentation" / "i18n" / "coverage.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    for name, row in report.items():
        print(name, {k: v for k, v in row.items() if not k.startswith("missing")})


if __name__ == "__main__":
    main()
