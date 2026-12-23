"""Build data/i18n/{ta,hi,te}.json from scripts/i18n_entries/part*.py (tuples of English, Tamil, Hindi, Telugu).

    python scripts/build_catalogues.py
Existing catalogue entries that are not in the parts (for example the first Tamil menu strings) are kept.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("ta", "hi", "te")


def main():
    out = {lang: {} for lang in LANGS}
    seed = ROOT / "data" / "translations_ta.json"
    if seed.exists():
        out["ta"].update(json.loads(seed.read_text(encoding="utf-8")))
    for part in sorted((ROOT / "scripts" / "i18n_entries").glob("part*.py")):
        spec = importlib.util.spec_from_file_location(part.stem, part)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for row in module.E:
            if len(row) != 4:
                sys.exit(f"{part.name}: bad row {row[0]!r}")
            for lang, text in zip(LANGS, row[1:]):
                if text and text.strip():
                    out[lang][row[0]] = text
    for lang, catalogue in out.items():
        path = ROOT / "data" / "i18n" / f"{lang}.json"
        path.write_text(json.dumps(catalogue, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
        print(lang, len(catalogue))


if __name__ == "__main__":
    main()
