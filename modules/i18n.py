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
    "this question", "Could not save", "Analysis cancelled.",
    "Scanning sound is on. Press to turn it off.", "Scanning sound is off. Press to turn it on.",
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
    """For stored or composed text such as 'Idli, sambar. Drink water.': whole text, then sentence by sentence."""
    if lang == "en" or not text:
        return text
    return translate_text(text, lang)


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


COLLECT = None      # the audit script sets this to a set to learn which pieces have no translation
_SENTENCES = re.compile(r"(?<=[.!?]) +(?=[A-Z0-9\"'(])")
_PARENS = re.compile(r"^(.*) \(([^()]*)\)([.,;]?)$", re.S)
_STOP = {"hi": "।"}


def _lookup(text: str, lang: str, cat: dict):
    """Exact match, with or without a final full stop."""
    if text in cat:
        return cat[text]
    if text[-1:] in (".", ";") and text[:-1] in cat:
        return cat[text[:-1]] + (_STOP.get(lang, ".") if text[-1] == "." else ";")
    return None


def translate_text(text: str, lang: str) -> str:
    """Exact match, then a {placeholder} pattern, then sentence by sentence, then clause by clause.
    Leading/trailing separators are kept. Anything that cannot be translated stays in English."""
    cat = catalogue(lang)
    if not cat or not text:
        return text
    found = _lookup(text, lang, cat)
    if found is not None:
        return found
    lead, core, trail = _EDGE.match(text).groups()
    if (lead or trail) and core:
        return lead + translate_text(core, lang) + trail
    stop = text[-1] == "." and not text.endswith("..")
    for candidate, tail in ((text, ""), (text[:-1], _STOP.get(lang, ".")) if stop else (None, "")):
        if candidate is None:
            continue
        for regex, target in _patterns(lang):
            m = regex.match(candidate)
            if m:
                try:
                    return target.format(**{k: (v if k.startswith("raw") else translate_text(v, lang))
                                            for k, v in m.groupdict().items()}) + tail
                except (KeyError, IndexError, ValueError):
                    break
    sentences = _SENTENCES.split(text)
    if len(sentences) > 1:
        return " ".join(translate_text(x, lang) for x in sentences)
    end = text[-1] if text[-1] in ".;" else ""
    body = text[:-1] if end else text
    for sep in ("; ", ": ", ", "):
        if len(_split_top(body, sep)) > 1:
            return _join(body, sep, end, lang, cat)
    m = _PARENS.match(body)
    if m:                                       # "Name (reason)"
        return f"{translate_text(m.group(1), lang)} ({translate_text(m.group(2), lang)}){m.group(3)}{_STOP.get(lang, '.') if end == '.' else end}"
    for sep in (" and ", " or "):
        if len(_split_top(body, sep)) > 1:
            return _join(body, sep, end, lang, cat)
    if end == "." and not body.endswith("."):         # "15 minutes." -> pattern or entry for "15 minutes"
        inner = translate_text(body, lang)
        if inner != body:
            return inner + _STOP.get(lang, ".")
    return text


def _split_top(text: str, sep: str) -> list:
    """Split at a separator that is not inside brackets, so 'Lemon rice (Pulihora, Chitranna)' stays whole."""
    pieces, depth, start, i = [], 0, 0, 0
    while i < len(text):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and text.startswith(sep, i):
            pieces.append(text[start:i])
            i += len(sep)
            start = i
            continue
        i += 1
    pieces.append(text[start:])
    return pieces


def _join(body: str, sep: str, end: str, lang: str, cat: dict) -> str:
    pieces = _split_top(body, sep)
    sources = pieces[:-1] + [pieces[-1] + end]          # the last piece keeps its full stop for the lookup
    done = [translate_text(p, lang) for p in sources]
    changed = [d != p for d, p in zip(done, sources)]
    if not any(changed):
        return body + end
    if sep in (" and ", " or "):
        word = cat.get(sep.strip(), sep.strip())
        out = done[0]
        for i in range(1, len(done)):
            glue = f" {word} " if changed[i - 1] and changed[i] else sep
            out += glue + done[i]
        return out
    return sep.join(done)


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
