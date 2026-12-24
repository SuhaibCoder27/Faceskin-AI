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


def derive_sentences(out: dict) -> None:
    """A page may show one sentence of a longer catalogue entry. When the translation has the same number of
    sentences as the English, add each sentence as its own entry (never replacing an existing one)."""
    import re
    english = re.compile(r"(?<=[.!?]) +(?=[A-Z0-9\"'(])")
    for lang, catalogue in out.items():
        stop = "।" if lang == "hi" else "."
        local = re.compile(r"(?<=[%s!?]) +" % re.escape(stop))
        added = {}
        for key, value in catalogue.items():
            parts = english.split(key)
            if len(parts) < 2:
                continue
            tparts = local.split(value)
            if len(tparts) != len(parts):
                continue
            for e, t in zip(parts, tparts):
                if e not in catalogue and e not in added and "{" not in e:
                    added[e] = t
        catalogue.update(added)
        print(lang, "sentence entries derived:", len(added))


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
    for catalogue in out.values():       # a name written with a stray space also works without it
        for key in [k for k in catalogue if k != k.strip() and k.strip() not in catalogue]:
            catalogue[key.strip()] = catalogue[key]
    derive_sentences(out)
    for lang, catalogue in out.items():
        path = ROOT / "data" / "i18n" / f"{lang}.json"
        path.write_text(json.dumps(catalogue, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
        print(lang, len(catalogue))


if __name__ == "__main__":
    main()
