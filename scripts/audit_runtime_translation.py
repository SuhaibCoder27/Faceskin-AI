"""Audit translation of what users actually see: render every page for many different answer sets and list
the text that still contains English words after translation.

    python -X utf8 scripts/audit_runtime_translation.py [ta] [hi] [te] [--json out.json] [--leaves out.json]

Dish and ingredient names (food_data.csv, dishes.json), brand names and units are allowed to stay in English.
"""
import csv
import html
import itertools
import json
import os
import random
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_tmp = Path(tempfile.mkdtemp(prefix="fs_audit_"))
os.environ["FACESKIN_DATABASE_URL"] = "sqlite:///" + (_tmp / "u.db").as_posix()
os.environ["FACESKIN_SECRET_KEY"] = "audit"
os.environ["MAIL_MODE"] = "preview"
import config  # noqa: E402

config.MIN_FACE_WIDTH = 60
config.BLUR_THRESHOLD = 5.0
config.MAIL_PREVIEW_DIR = _tmp / "mail"
from app import app  # noqa: E402
from modules import i18n  # noqa: E402

PAGES = ["/", "/upload", "/scanner", "/results", "/questions", "/my-plan", "/skincare", "/diet", "/exercise",
         "/lifestyle", "/bmi", "/report", "/dashboard", "/settings", "/about", "/privacy"]
PUBLIC_PAGES = ["/login", "/register", "/forgot", "/about", "/privacy"]      # what a visitor sees before signing in


def signed_in(client, verified=True):
    """A signed-in session for the sample person (the whole app needs a verified account)."""
    from extensions import db
    from models import User
    from modules import clock
    email = "audit@example.com" if verified else "pending@example.com"
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        if user is None:
            user = User(email=email, full_name="Audit Person", language="en", password_hash="x", privacy_ack_at=clock.utcnow(),
                        email_verified_at=clock.utcnow() if verified else None)
            db.session.add(user)
            db.session.commit()
        uid = user.id
    with client.session_transaction() as session:
        session["_user_id"] = str(uid)
        session["_fresh"] = True
    return client
ALLOWED = {"FaceSkin", "kcal", "SPF", "PDF", "WHO", "UTC", "BMI", "OpenCV", "Surya", "Namaskar", "PA", "URL", "MB", "JPG",
           "PNG", "WEBP", "AI", "ACNE", "MediaPipe", "Keras", "TensorFlow", "Asia", "Kolkata", "DermNet", "ICCV", "USDA",
           "Hayashi", "CSRF", "SMTP", "Gmail", "CC", "BY", "SA", "GL", "IST", "Noto", "Sans", "non", "comedogenic", "pH", "PCA", "UVA", "UVB", "INDB", "kaolin", "Multani", "mitti", "fuller", "earth", "Sobel", "CIELAB", "Local", "Binary", "Patterns", "LBP", "Playfair", "Display", "Manrope", "Flask", "Python", "NumPy", "Pandas", "scikit", "learn", "SQLite", "ReportLab", "YuNet", "DNN", "MobileNetV2", "EfficientNetB0", "Chart", "DOI", "app", "WebP", "Wikimedia", "Commons", "Creative", "SIL", "Open", "Font", "License", "FoodData", "Central", "macro", "SR", "Legacy", "Language", "Deep", "Learning", "Powered", "Facial", "Applied", "Sciences", "Educational", "Research", "Institute", "Lao", "Dynamic", "Personalized", "Recipe", "Recommendations", "Based", "Recognition", "Technology", "TensorFlow", "MediaPipe", "OpenCV", "Landmarker", "Face", "Information", "Tech"}
ALLOWED |= {"pending", "example", "com", "Audit", "Person"}          # the sample accounts' own names and e-mail addresses
HEX = re.compile(r"#[0-9a-fA-F]{6}")
CREDIT = re.compile(r"\.(webp|jpg|JPG)\b|^(AlexanderVanLoon|Ellywa|Compassfoodie|Nandhinikandhasamy|Mohamed Shareef|Narayanan|Prof\.|Dhanush)")
# dates are written in the page language at render time (app.date_label); time-zone ids and e-mail addresses are identifiers
IDENTIFIER = re.compile(r"^[\s·—→•-]*((Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day, \d{1,2} [A-Z][a-z]+( → (Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day, \d{1,2} [A-Z][a-z]+)?|[A-Z][A-Za-z]+/[A-Z][A-Za-z_]+|\S+@\S+)[\s·]*$")
RAW_PREFIXES = ("Allergy ingredients to look for", "Allergies you typed are matched")


def dish_words():
    """Words of dish names that are used as they are (Idli, Sambar...). Descriptive words are NOT allowed."""
    words = set()
    for row in csv.DictReader(open(ROOT / "data" / "food_data.csv", encoding="utf-8")):
        words.update(re.findall(r"[A-Za-z]{3,}", re.sub(r"\(.*?\)", " ", row["name"])) if False else [])
    return words


def text_nodes(page: str):
    page = re.sub(r"<(script|style|textarea)[^>]*>.*?</\1>", " ", page, flags=re.S)
    for chunk in re.split(r"<[^>]+>", page):
        chunk = re.sub(r"\s+", " ", html.unescape(chunk)).strip()
        if chunk:
            yield chunk


def personas(n=40):
    rnd = random.Random(7)
    feel = ["tight", "comfortable", "shiny_all", "shiny_tzone", "unsure"]
    diets = ["vegetarian", "nonveg", "vegan", "eggetarian"]
    fit = ["beginner", "some", "regular"]
    conc = ["acne", "oiliness", "dryness", "redness", "dark_spots", "uneven_tone", "dark_circles", "pores", "fine_lines"]
    allergies = ["peanut", "dairy", "gluten", "egg", "soy", "fish", "tree_nut", "shellfish", "sesame"]
    restr = ["no_onion_garlic", "avoid_dairy", "low_sugar", "south_indian"]
    lim = ["knee", "back", "pregnancy", "heart", "asthma", "wrist", "none"]
    age = ["13-17", "18-25", "26-35", "36-45", "46-60", "60+"]
    out = []
    for i in range(n):
        out.append({"age_range": age[i % 6], "diet_type": diets[i % 4], "fitness": fit[i % 3], "skin_feel": feel[i % 5],
                    "concerns": rnd.sample(conc, rnd.randint(1, 4)), "allergies": rnd.sample(allergies, rnd.randint(0, 2)),
                    "restrictions": rnd.sample(restr, rnd.randint(0, 3)), "limitations": rnd.sample(lim, rnd.randint(0, 2)),
                    "sensitivity": rnd.choice(["yes", "no", "unsure"]), "tight_after_wash": rnd.choice(["yes", "no"]),
                    "skin_irritated": rnd.choice(["yes", ""]), "budget": rnd.choice(["low", "medium", "flexible"]),
                    "minutes": rnd.choice(["15", "20", "30", "45", "60"]), "exercise_time": rnd.choice(["morning", "evening"]),
                    "existing_products": rnd.sample(["cleanser", "moisturiser", "sunscreen", "active", "prescription"], rnd.randint(0, 3)),
                    "other_allergies": rnd.choice(["", "mango", "mushroom"]), "dislikes": rnd.choice(["", "brinjal, okra"]),
                    "likes": rnd.choice(["", "ragi, spinach"]), "ingredients_have": rnd.choice(["", "rice, moong"]),
                    "region": rnd.choice(["any", "south", "north"]), "cook_time": rnd.choice(["any", "quick", "moderate"]),
                    "food_budget": rnd.choice(["affordable", "moderate", "premium"]),
                    "meal_style": rnd.choice(["none", "light_dinner", "protein_focus", "one_pot"]),
                    "preferred_activities": rnd.sample(["walking", "yoga", "stretching", "breathing", "bodyweight", "jogging"], rnd.randint(0, 3)),
                    "exercise_setting": rnd.choice(["either", "home", "outdoor"])})
    return out


def audit(langs, count=40):
    """Return {english sentence: {languages in which it is still partly English}} over `count` simulated users."""
    dish = dish_words()
    photo = (ROOT / "tests" / "fixtures" / "astronaut.png").read_bytes()
    found = {}
    from werkzeug.datastructures import MultiDict  # noqa: F401
    for idx, persona in enumerate(personas(count)):
        client = signed_in(app.test_client())
        if idx % 2 == 0:                       # half of the people also upload a photo
            client.post("/analyse", data={"consent": "yes", "image": (__import__("io").BytesIO(photo), "f.png")},
                        headers={"X-CSRF-Token": _tok(client)}, content_type="multipart/form-data")
        data = {k: v for k, v in persona.items() if v not in ("", [])}
        data["csrf_token"] = _tok(client)
        client.post("/questions", data=data)
        pages = PAGES if idx < 6 else ["/my-plan", "/skincare", "/diet", "/exercise", "/lifestyle", "/results"]
        visits = [(client, url) for url in pages]
        if idx < 6:                            # account pages of the plan the questionnaire just saved
            from models import WellnessPlan
            with app.app_context():
                saved = WellnessPlan.query.order_by(WellnessPlan.id.desc()).first()
                saved_id = saved.id if saved else None
            if saved_id:
                visits += [(client, u) for u in ("/account", "/account/profile", f"/plan/{saved_id}", f"/plan/{saved_id}/review")]
        if idx < 6:                            # the screens that come before the app opens
            visits += [(app.test_client(), url) for url in PUBLIC_PAGES]
            visits += [(signed_in(app.test_client(), verified=False), "/verify-pending")]
        for browser, url in visits:
            body = browser.get(url).get_data(as_text=True)
            for node in text_nodes(body):
                for unit in _units(node):
                    for lang in langs:
                        done = i18n.translate_text(unit, lang)
                        if unit.startswith(RAW_PREFIXES) and done != unit:
                            continue          # the ingredient names are the English words printed on product labels
                        if IDENTIFIER.match(unit):
                            continue
                        if CREDIT.search(unit) or unit.startswith(("Lao et al", "Python, Flask", "AI-Powered", ", vol", "Educational and Research")):
                            continue          # file names, people, a citation, the project title and the tool list stay as they are
                        if [w for w in re.findall(r"[A-Za-z]{3,}", HEX.sub("", done)) if w not in ALLOWED and w not in dish]:
                            found.setdefault(unit, set()).add(lang)
    return found


def main():
    langs = [a for a in sys.argv[1:] if a in ("ta", "hi", "te")] or ["ta", "hi", "te"]
    found = audit(langs)
    rows = sorted(found)
    leaves = rows
    print("sentence-sized pieces still partly in English:", len(rows), {l: sum(l in found[r] for r in rows) for l in langs})
    if "--leaves" in sys.argv:
        Path(sys.argv[sys.argv.index("--leaves") + 1]).write_text(json.dumps(leaves, ensure_ascii=False, indent=1), encoding="utf-8")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(
            json.dumps([{"text": r, "languages": sorted(found[r])} for r in rows], ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        for r in rows[:400]:
            print(" -", r[:200])


def _units(node):
    """The sentence-sized pieces that a translator would be given."""
    for part in node.split(" · "):
        yield from i18n._SENTENCES.split(part.strip())


def _tok(client):
    return re.search(r'name="csrf-token" content="(\w+)"', client.get("/about").get_data(as_text=True)).group(1)


if __name__ == "__main__":
    main()
