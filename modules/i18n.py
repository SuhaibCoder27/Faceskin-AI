"""Local, free translation: JSON catalogues keyed by the English text (no translation service is called).

data/i18n/<lang>.json maps an English sentence to its translation. Anything missing falls back to English, so a
gap never breaks a page. Names, e-mails, numbers and scientific identifiers are never passed through here.
"""
import json
import re
from functools import lru_cache

import config

JS_STRINGS = [
    "Sending your photo to this computer's server…", "Sending your photo…",
    "Checking photo quality and measuring your skin regions…", "Done. Opening your results…",
    "Could not reach the server. Check that it is running and try again.", "Please retake the photo",
    "That did not work", "Unknown error", "Please tick the consent box before starting the camera.",
    "This browser cannot use the camera here. Open the app on http://127.0.0.1 or use photo upload.",
    "Camera permission was denied. Allow it in the browser's address bar, or upload a photo.",
    "No usable camera was found. Please upload a photo instead.", "Please choose a JPG, PNG or WEBP image.",
    "The image must be smaller than {n} MB.", "Step {n} of {m}: {title}", "Please choose an answer for:",
    "this question", "Could not save",
]
LANGUAGES = {"en": "English", "ta": "தமிழ்", "hi": "हिन्दी", "te": "తెలుగు"}
_SPLIT = re.compile(r"(, | and | or |\. |: )")


@lru_cache(maxsize=None)
def catalogue(lang: str) -> dict:
    if lang == "en" or lang not in LANGUAGES:
        return {}
    path = config.DATA_DIR / "i18n" / f"{lang}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def clear_cache() -> None:
    catalogue.cache_clear()


def normalise(lang) -> str:
    return lang if lang in LANGUAGES else "en"


def translate(text: str, lang: str = "en", **values) -> str:
    """Translate one sentence. {placeholders} are filled after translating."""
    if not isinstance(text, str) or not text:
        return text
    out = catalogue(lang).get(text, text)
    if values:
        try:
            out = out.format(**values)
        except (KeyError, IndexError, ValueError):
            out = text.format(**values) if "{" in text else text
    return out


def translate_dynamic(text: str, lang: str = "en") -> str:
    """For stored plan text such as 'Idli, sambar. Drink water.': try the whole text, then piece by piece."""
    if lang == "en" or not text:
        return text
    cat = catalogue(lang)
    if text in cat:
        return cat[text]
    parts = _SPLIT.split(text)
    if len(parts) == 1:
        return text
    joiner = {", ": ", ", ". ": ". ", ": ": ": ", " and ": " " + cat.get("and", "and") + " ",
              " or ": " " + cat.get("or", "or") + " "}
    out = []
    for i, part in enumerate(parts):
        out.append(joiner.get(part, part) if i % 2 else cat.get(part, cat.get(part.strip(), part)))
    return "".join(out)


def missing(lang: str, texts) -> list:
    cat = catalogue(lang)
    return sorted({t for t in texts if t and t not in cat})


# ---------------------------------------------------------------- patterns and whole pages
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


@lru_cache(maxsize=None)
def _patterns(lang: str):
    """Catalogue keys that contain {name} placeholders, as (regex, translated text) pairs."""
    out = []
    for source, target in catalogue(lang).items():
        if _PLACEHOLDER.search(source):
            regex = "".join(f"(?P<{p[1:-1]}>.+?)" if _PLACEHOLDER.fullmatch(p) else re.escape(p)
                            for p in re.split(r"(\{\w+\})", source))
            out.append((re.compile("^" + regex + "$", re.S), target))
    out.sort(key=lambda pair: -len(pair[0].pattern))
    return tuple(out)


def _clear_all():
    catalogue.cache_clear()
    _patterns.cache_clear()
    _node.cache_clear()


clear_cache = _clear_all


_EDGE = re.compile(r"^([\s—·→•-]*)(.*?)([\s·→•]*)$", re.S)


def translate_text(text: str, lang: str) -> str:
    """Exact match, then a {placeholder} pattern, then piece by piece. Leading/trailing separators are kept."""
    cat = catalogue(lang)
    if not cat or not text:
        return text
    if text in cat:
        return cat[text]
    lead, core, trail = _EDGE.match(text).groups()
    if (lead or trail) and core:
        return lead + translate_text(core, lang) + trail
    for regex, target in _patterns(lang):
        m = regex.match(text)
        if m:
            try:
                return target.format(**{k: translate_text(v, lang) for k, v in m.groupdict().items()})
            except (KeyError, IndexError, ValueError):
                break
    return translate_dynamic(text, lang)


@lru_cache(maxsize=20000)
def _node(text: str, lang: str) -> str:
    core = " ".join(text.split())
    if " · " in core:
        return " · ".join(translate_text(p, lang) for p in core.split(" · "))
    return translate_text(core, lang)


import html as _html  # noqa: E402

_TAG = re.compile(r"(<[^>]*>)")
_ATTR = re.compile(r'(\s(?:aria-label|title|placeholder|alt|data-label|data-t)=)"([^"]*)"')
_SKIP_OPEN = re.compile(r"<(script|style|textarea|pre|code)\b", re.I)
_SKIP_CLOSE = re.compile(r"</(script|style|textarea|pre|code)\s*>", re.I)


def translate_html(page: str, lang: str) -> str:
    """Translate the visible text and the accessible names of a rendered page. Markup is left untouched."""
    if lang == "en" or not catalogue(lang):
        return page
    out, skip = [], 0
    for piece in _TAG.split(page):
        if piece.startswith("<"):
            if _SKIP_OPEN.match(piece):
                skip += 1
            elif _SKIP_CLOSE.match(piece):
                skip = max(0, skip - 1)
            elif "=" in piece and not skip:
                piece = _ATTR.sub(lambda m: f'{m.group(1)}"{_html.escape(_node(_html.unescape(m.group(2)), lang), quote=True)}"'
                                  if m.group(2).strip() else m.group(0), piece)
            out.append(piece)
        elif skip or not piece.strip():
            out.append(piece)
        else:
            lead = piece[:len(piece) - len(piece.lstrip())]
            trail = piece[len(piece.rstrip()):]
            core = _html.unescape(piece.strip())
            out.append(lead + _html.escape(_node(core, lang), quote=False) + trail)
    return "".join(out)
