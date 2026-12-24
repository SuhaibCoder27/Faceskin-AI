"""List every English string a visitor can see, so the translation catalogues can be checked for gaps.

    python scripts/harvest_strings.py            writes documentation/i18n/source_strings.json
Pages are rendered with three personas (visitor, signed-in with a saved plan, finished questionnaire), then
the strings in the JSON recommendation data and the Python messages are added.
"""
import html as _html
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tmp = Path(tempfile.mkdtemp(prefix="fs_harvest_"))
os.environ["FACESKIN_DATABASE_URL"] = "sqlite:///" + (tmp / "h.db").as_posix()
os.environ["MAIL_MODE"] = "preview"
import config  # noqa: E402

config.MAIL_PREVIEW_DIR = tmp / "mail"
from app import app  # noqa: E402

TAG = re.compile(r"(<[^>]*>)")
ATTR = re.compile(r'\s(?:aria-label|title|placeholder|alt)="([^"]*)"')
SKIP_O = re.compile(r"<(script|style|textarea|pre|code)\b", re.I)
SKIP_C = re.compile(r"</(script|style|textarea|pre|code)\s*>", re.I)
found = set()


def nodes(page: str):
    skip = 0
    for piece in TAG.split(page):
        if piece.startswith("<"):
            if SKIP_O.match(piece):
                skip += 1
            elif SKIP_C.match(piece):
                skip = max(0, skip - 1)
            elif not skip:
                for m in ATTR.finditer(piece):
                    yield _html.unescape(m.group(1))
        elif not skip and piece.strip():
            yield _html.unescape(" ".join(piece.split()))


def take(page):
    for n in nodes(page):
        for part in (n.split(" · ") if " · " in n else [n]):
            if re.search(r"[A-Za-z]{2}", part):
                found.add(part)


PAGES = ["/", "/dashboard", "/scanner", "/upload", "/results", "/skincare", "/diet", "/exercise", "/lifestyle",
         "/bmi", "/report", "/about", "/privacy", "/settings", "/questions", "/my-plan", "/login", "/register",
         "/forgot", "/nope"]
ANSWERS = {"age_range": "26-35", "diet_type": "nonveg", "fitness": "beginner", "skin_feel": "shiny_tzone",
           "concerns": ["acne", "dark_spots"], "restrictions": ["avoid_dairy"], "sensitivity": "yes"}


def run():
    app.config["TESTING"] = True
    c = app.test_client()
    def tok():
        return re.search(r'name="csrf-token" content="(\w+)"', c.get("/about").get_data(as_text=True)).group(1)
    for u in PAGES:
        take(c.get(u).get_data(as_text=True))
    c.post("/questions", data={**ANSWERS, "csrf_token": tok()})
    for u in PAGES:
        take(c.get(u).get_data(as_text=True))
    c.post("/register", data={"full_name": "Ana Rao", "email": "ana@example.com", "password": "correct horse battery",
                              "confirm": "correct horse battery", "language": "en", "privacy": "yes", "reminders": "yes",
                              "csrf_token": tok()})
    c.post("/questions", data={**ANSWERS, "csrf_token": tok()})
    for u in PAGES + ["/account", "/account?day=3", "/account/profile", "/plan/1", "/plan/1/review", "/plan/1/review?x=1"]:
        take(c.get(u).get_data(as_text=True))
    # validation messages
    for form in ({}, {"age_range": "x"}):
        r = c.post("/questions", data={**form, "csrf_token": tok()}, follow_redirects=True)
        take(r.get_data(as_text=True))
    c.post("/logout", data={"csrf_token": tok()})
    for data in ({"email": "a@b.co", "password": "x"}, ):
        take(c.post("/login", data={**data, "csrf_token": tok()}).get_data(as_text=True))
    take(c.post("/register", data={"email": "bad", "csrf_token": tok()}).get_data(as_text=True))


def data_strings():
    out = set()

    def walk(o):
        if isinstance(o, str):
            if re.search(r"[A-Za-z]{3}", o) and len(o) < 600:
                out.add(o)
        elif isinstance(o, dict):
            for k, v in o.items():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for f in sorted((ROOT / "data").glob("*.json")):
        if f.name.startswith("translations") or f.parent.name == "i18n":
            continue
        walk(json.loads(f.read_text(encoding="utf-8")))
    return out


def code_strings():
    out = set()
    pat = re.compile(r'''(?:\bT|\bt|translate)\(\s*(?:f?)("(?:[^"\\]|\\.)+"|'(?:[^'\\]|\\.)+')''')
    for f in list((ROOT / "accounts.py",), ) + list((ROOT / "modules").glob("*.py")) + [ROOT / "app.py"]:
        for m in pat.finditer(f.read_text(encoding="utf-8")):
            try:
                out.add(eval(m.group(1)))
            except Exception:
                pass
    return out


if __name__ == "__main__":
    run()
    result = {"pages": sorted(found), "data": sorted(data_strings() - found), "code": sorted(code_strings())}
    out = ROOT / "documentation" / "i18n"
    out.mkdir(parents=True, exist_ok=True)
    (out / "source_strings.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print({k: len(v) for k, v in result.items()})
