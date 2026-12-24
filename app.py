"""FaceSkin AI - Flask web application.

Start with:  python app.py   then open http://127.0.0.1:5000
"""
import datetime
import hmac
import click
import json
import logging
import secrets
import threading

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, send_file, session, url_for)
from flask_login import current_user
from werkzeug.exceptions import HTTPException

import config
from extensions import db, login_manager, migrate
from modules import i18n, plans
from modules import bmi, diet, exercise, lifestyle, pipeline, questionnaire, session_store, skincare, wellness
from modules import face_landmarks, face_regions, feature_extraction
from modules.acne_classifier import acne_model
from modules.face_detection import ModelMissingError
from modules.image_loader import ImageError
from modules.model_performance import acne_performance, skin_performance
from modules.report_generator import create_report
from modules.rules import load_rules
from modules.skin_classifier import skin_type_model
from modules.validation import FormError, choice, choices, number, words

app = Flask(__name__)
app.config.update(
    SECRET_KEY=config.SECRET_KEY,
    MAX_CONTENT_LENGTH=(config.MAX_UPLOAD_MB + 1) * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=config.COOKIE_SECURE,
    REMEMBER_COOKIE_HTTPONLY=True,
    REMEMBER_COOKIE_SAMESITE="Lax",
    REMEMBER_COOKIE_SECURE=config.COOKIE_SECURE,
    SQLALCHEMY_DATABASE_URI=config.DATABASE_URL,
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
)
db.init_app(app)
migrate.init_app(app, db, directory=str(config.BASE_DIR / "migrations"))
login_manager.init_app(app)
login_manager.login_view = "account.login"
login_manager.login_message = None
app.json.sort_keys = False      # keep facial regions in top-to-bottom order
log = logging.getLogger("faceskin")


# ---------------------------------------------------------------- helpers
def session_id() -> str:
    if "sid" not in session:
        session["sid"] = session_store.new_id()
    return session["sid"]


def current() -> dict:
    """This visitor's in-memory data; a signed-in user's saved answers are restored when memory is empty."""
    return plans.visitor_data(current_user, session_id())


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def current_language() -> str:
    """Signed-in user's saved language, else this browser's choice (session or cookie), else English."""
    if current_user.is_authenticated:
        return i18n.normalise(current_user.language)
    return i18n.normalise(session.get("language") or request.cookies.get("fs_lang"))


def translate(text: str, **values) -> str:
    return i18n.translate(text, getattr(g, "lang", None) or current_language(), **values)


def date_label(day) -> str:
    """A date with the weekday and month in the page language (numbers stay as digits)."""
    names = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    months = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
              "October", "November", "December")
    return f"{translate(names[day.weekday()])}, {day.day} {translate(months[day.month - 1])}"


app.jinja_env.globals["date_label"] = date_label


@app.before_request
def pick_language():
    g.lang = current_language()


def model_status() -> dict:
    return {
        "Face detection (OpenCV DNN)": config.YUNET_MODEL.exists(),
        "Facial landmarks (MediaPipe)": config.LANDMARK_MODEL.exists(),
        "Skin type model": skin_type_model.is_available(),
        "Acne severity model": acne_model.is_available(),
    }


# Globals (not a context processor) so that imported macros can use them too.
app.jinja_env.globals.update(t=translate, csrf_token=csrf_token,
                             acne_performance=acne_performance, skin_performance=skin_performance)


@app.context_processor
def template_values():
    lang = getattr(g, "lang", "en")
    js = {k: i18n.translate(k, lang) for k in i18n.JS_STRINGS} if lang != "en" else {}
    return {"language": lang, "languages": i18n.LANGUAGES, "dynamic": lambda text: i18n.translate_dynamic(text, lang),
            "js_messages": json.dumps(js, ensure_ascii=False) if js else ""}


# Pages anyone may open without signing in. Everything else needs a signed-in, e-mail-verified account.
PUBLIC_ENDPOINTS = {
    "static", "about", "privacy",
    "account.login", "account.register", "account.verify", "account.forgot", "account.reset",
    "account.set_language", "account.unsubscribe",
}
# A signed-in account that has not confirmed its e-mail address may only do these.
UNVERIFIED_ENDPOINTS = {"account.pending", "account.resend_verification", "account.logout"}


def wants_json() -> bool:
    return request.path.startswith("/api/") or request.path == "/analyse" \
        or request.headers.get("X-CSRF-Token") is not None or request.is_json


@app.before_request
def require_verified_account():
    """The server-side gate: it protects pages and API endpoints alike (hiding links is not enough)."""
    endpoint = request.endpoint
    if endpoint is None or endpoint in PUBLIC_ENDPOINTS:
        return None
    if not current_user.is_authenticated:
        if wants_json():
            return jsonify(errors=[translate("Please sign in to continue.")], login=url_for("account.login")), 401
        target = request.full_path.rstrip("?") if request.method == "GET" and request.path != "/" else None
        return redirect(url_for("account.login", next=target) if target else url_for("account.login"))
    if not current_user.verified and endpoint not in UNVERIFIED_ENDPOINTS:
        if wants_json():
            return jsonify(errors=[translate("Please confirm your e-mail address to continue.")],
                           verify=url_for("account.pending")), 403
        return redirect(url_for("account.pending"))
    return None


@app.before_request
def check_csrf():
    """Every POST must carry the token from our own pages."""
    if request.method == "POST":
        sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
        if not hmac.compare_digest(sent.encode(), session.get("csrf", "").encode()) or not sent:
            abort(400, "Your page expired. Please reload and try again.")


@app.after_request
def security_headers(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
        "style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"   # results are private
    lang = getattr(g, "lang", "en")
    if lang != "en" and response.mimetype == "text/html" and not response.direct_passthrough:
        response.set_data(i18n.translate_html(response.get_data(as_text=True), lang))
    elif lang != "en" and response.is_json and request.path == "/analyse":
        data = response.get_json(silent=True) or {}
        if "errors" in data:
            data["errors"] = [i18n.translate_text(e, lang) for e in data["errors"]]
            response.set_data(app.json.dumps(data))
    return response


# ---------------------------------------------------------------- pages
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/dashboard")
def dashboard():
    data = current()
    analysis, profile = data["analysis"], data["profile"]
    return render_template("dashboard.html", analysis=analysis, profile=profile,
                           routine=skincare.build_routine(analysis, profile) if analysis or profile else None,
                           diet_plan=diet.build_plan(profile, analysis),
                           exercise_plan=exercise.build_plan(profile),
                           models=model_status())


@app.route("/scanner")
def scanner():
    return render_template("scanner.html")


@app.route("/upload")
def upload():
    return render_template("upload.html", max_mb=config.MAX_UPLOAD_MB)


@app.route("/analyse", methods=["POST"])
def analyse():
    """Receives a photo from the upload page or the webcam."""
    if request.form.get("consent") != "yes":
        return jsonify(errors=["Please give consent before your photo is processed."]), 400
    file = request.files.get("image")
    if file is None or not file.filename:
        return jsonify(errors=["Please choose a photo first."]), 400
    try:
        result = pipeline.analyse(file.read(), file.filename)
    except pipeline.RetakeRequired as error:
        return jsonify(errors=error.reasons, retake=True), 422
    except ImageError as error:
        return jsonify(errors=[str(error)]), 400
    except ModelMissingError as error:
        return jsonify(errors=[str(error)]), 503
    except Exception:
        log.exception("Analysis failed")      # details stay on the server
        return jsonify(errors=["The photo could not be analysed. Please try another one."]), 500
    # A new photo means a new prediction, so an earlier accept/reject no longer applies.
    session_store.update(session_id(), analysis=result, profile={"acne_ai": None, "skin_ai": None})
    return jsonify(redirect=url_for("results"))


@app.route("/results")
def results():
    analysis = current()["analysis"]
    return render_template("results.html", analysis=analysis,
                           labels=face_regions.LABELS,
                           descriptions=feature_extraction.DESCRIPTIONS)


@app.route("/delete-data", methods=["POST"])
def delete_data():
    session_store.delete(session_id())
    flash("Your photo, results and answers were deleted.", "success")
    return redirect(url_for("dashboard"))


def save_profile(read_form, endpoint: str):
    """Validate a form, remember the answers and reload the page."""
    try:
        session_store.update(session_id(), profile=read_form(request.form))
        flash("Saved.", "success")
    except FormError as error:
        flash(str(error), "danger")
    return redirect(url_for(endpoint))


@app.route("/questions", methods=["GET", "POST"])
def questions():
    """The one short questionnaire that personalises everything."""
    data = current()
    if request.method == "POST":
        try:
            session_store.update(session_id(), profile=questionnaire.parse(request.form))
            remember_plan_for_account()
            return redirect(url_for("my_plan"))
        except FormError as error:
            flash(str(error), "danger")
    return render_template("questions.html", profile=data["profile"], analysis=data["analysis"],
                           q=questionnaire, allergens=diet.allergen_labels(),
                           limitation_options=[(k, v["label"]) for k, v in
                                               load_rules("exercise_rules.json")["limitations"].items()],
                           fitness_options=[(k, v[0]) for k, v in questionnaire.FITNESS.items()],
                           goal_options=[(k, v["label"]) for k, v in load_rules("exercise_rules.json")["goals"].items()],
                           fitness_selected={"low": "beginner", "moderate": "some", "high": "regular"}.get(
                               data["profile"].get("activity_level"), "beginner"),
                           diet_types=diet.DIET_TYPES, dm=diet, schedule=wellness.schedule_of(data["profile"]))


def remember_plan_for_account() -> None:
    """Signed-in users: keep the answers, and save a seven-day plan if they do not already have a current one."""
    if not current_user.is_authenticated:
        return
    data = current()
    if plans.active_plan(current_user) is None:
        plans.create_plan(current_user, data["analysis"], data["profile"])      # also saves the answers
        flash(translate("Your seven-day plan is saved. Day 1 is today."), "success")
    else:
        plans.save_questionnaire(current_user, data["profile"])
        flash(translate("Your answers are saved. Your current plan carries on; you can start a new one from your account page."), "success")


@app.route("/my-plan")
def my_plan():
    data = current()
    plan = wellness.build(data["analysis"], data["profile"]) if data["profile"].get("questionnaire_done") else None
    return render_template("my_plan.html", analysis=data["analysis"], profile=data["profile"], plan=plan,
                           labels=face_regions.LABELS, q=questionnaire)


@app.route("/my-plan/timings", methods=["POST"])
def my_plan_timings():
    return save_profile(questionnaire.parse_schedule, "my_plan")


@app.route("/skincare", methods=["GET", "POST"])
def skincare_page():
    if request.method == "POST":
        return save_profile(lambda form: {
            "skin_type": choice(form, "skin_type", "Skin type", skincare.SKIN_TYPES, required=False),
            "acne_level": choice(form, "acne_level", "Acne level", skincare.ACNE_GRADES, required=False),
            "sensitivity": choice(form, "sensitivity", "Sensitivity", ("yes", "no"), required=False),
            "acne_ai": choice(form, "acne_ai", "AI acne suggestion", ("accept", "reject"), required=False),
            "skin_ai": choice(form, "skin_ai", "AI skin type suggestion", ("accept", "reject"), required=False),
            "skin_preferences": choices(form, "skin_preferences",
                                        load_rules("skincare_rules.json")["preferences"]),
        }, "skincare_page")
    data = current()
    return render_template("skincare.html", analysis=data["analysis"], profile=data["profile"],
                           routine=skincare.build_routine(data["analysis"], data["profile"]))


@app.route("/diet", methods=["GET", "POST"])
def diet_page():
    if request.method == "POST":
        return save_profile(lambda form: {
            "age": number(form, "age", "Age", 5, 110, integer=True),
            "diet_type": choice(form, "diet_type", "Diet preference", diet.DIET_TYPES),
            "allergies": choices(form, "allergies", diet.allergen_labels()),
            "other_allergies": words(form, "other_allergies"),
            "dislikes": words(form, "dislikes"),
            "likes": words(form, "likes"),
            "ingredients_have": words(form, "ingredients_have"),
            "region": choice(form, "region", "Regional food preference", diet.REGIONS, required=False) or "any",
            "south_indian": choice(form, "region", "Regional food preference", diet.REGIONS, required=False) == "south",
            "cook_time": choice(form, "cook_time", "Cooking time", diet.COOK_TIMES, required=False) or "any",
            "food_budget": choice(form, "food_budget", "Food budget", diet.FOOD_BUDGETS, required=False) or "premium",
            "meal_style": choice(form, "meal_style", "Meal preference", diet.MEAL_STYLES, required=False) or "none",
            "diet_goal": choice(form, "diet_goal", "Dietary goal", diet.GOALS, required=False),
        }, "diet_page")
    data = current()
    profile = data["profile"]
    return render_template("diet.html", profile=profile,
                           plan=diet.build_plan(profile, data["analysis"]),
                           diet_types=diet.DIET_TYPES, allergens=diet.allergen_labels(),
                           goals=diet.GOALS, dm=diet, data_ready=diet.data_available())


@app.route("/exercise", methods=["GET", "POST"])
def exercise_page():
    rules = load_rules("exercise_rules.json")
    if request.method == "POST":
        return save_profile(lambda form: {
            "age": number(form, "age", "Age", 5, 110, integer=True),
            "height": number(form, "height", "Height (cm)", *bmi.HEIGHT_RANGE_CM, required=False),
            "weight": number(form, "weight", "Weight (kg)", *bmi.WEIGHT_RANGE_KG, required=False),
            "activity_level": choice(form, "activity_level", "Activity level", exercise.ACTIVITY_LEVELS),
            "fitness_goal": choice(form, "fitness_goal", "Fitness goal", rules["goals"]),
            "minutes": number(form, "minutes", "Available time (minutes)", 10, 120, integer=True),
            "experience": choice(form, "experience", "Experience", exercise.EXPERIENCE),
            "limitations": choices(form, "limitations", rules["limitations"]),
            "preferred_activities": choices(form, "preferred_activities", questionnaire.PREFERRED_ACTIVITIES),
            "exercise_setting": choice(form, "exercise_setting", "Exercise setting",
                                       questionnaire.EXERCISE_SETTINGS, required=False) or "either",
        }, "exercise_page")
    profile = current()["profile"]
    return render_template("exercise.html", profile=profile, plan=exercise.build_plan(profile),
                           rules=rules, levels=exercise.ACTIVITY_LEVELS,
                           experience=exercise.EXPERIENCE, q=questionnaire)


@app.route("/lifestyle", methods=["GET", "POST"])
def lifestyle_page():
    if request.method == "POST":
        return save_profile(lambda form: {
            "sleep_hours": number(form, "sleep_hours", "Sleep hours", 0, 16, required=False),
            "water_glasses": number(form, "water_glasses", "Glasses of water", 0, 30, required=False),
            "stress_level": choice(form, "stress_level", "Stress level",
                                   ("low", "medium", "high"), required=False),
            "outdoor_hours": number(form, "outdoor_hours", "Hours outdoors", 0, 16, required=False),
        }, "lifestyle_page")
    profile = current()["profile"]
    return render_template("lifestyle.html", profile=profile,
                           guidance=lifestyle.build_guidance(profile))


@app.route("/bmi", methods=["GET", "POST"])
def bmi_page():
    result, form = None, {}
    profile = current()["profile"]
    if request.method == "POST":
        form = request.form
        try:
            age = number(form, "age", "Age", 5, 110, integer=True)
            height = number(form, "height", "Height (cm)", *bmi.HEIGHT_RANGE_CM)
            weight = number(form, "weight", "Weight (kg)", *bmi.WEIGHT_RANGE_KG)
            result = bmi.calculate_bmi(height, weight, age)
            session_store.update(session_id(), profile={"age": age, "height": height, "weight": weight})
        except (FormError, ValueError) as error:
            flash(str(error), "danger")
    return render_template("bmi.html", result=result, form=form, profile=profile)


@app.route("/report")
def report_page():
    data = current()
    return render_template("report.html", analysis=data["analysis"], profile=data["profile"])


@app.route("/report/download", methods=["POST"])
def report_download():
    data = current()
    analysis, profile = data["analysis"], data["profile"]
    if not analysis and not profile:
        flash("There is nothing to put in a report yet.", "warning")
        return redirect(url_for("report_page"))
    height, weight, age = profile.get("height"), profile.get("weight"), profile.get("age")
    plan = wellness.build(analysis, profile) if profile.get("questionnaire_done") else None
    pdf = create_report(
        wellness=plan,
        analysis=analysis,
        routine=skincare.build_routine(analysis, profile),
        diet_plan=diet.build_plan(profile, analysis),
        exercise_plan=exercise.build_plan(profile),
        guidance=lifestyle.build_guidance(profile),
        bmi_result=bmi.calculate_bmi(height, weight, age) if height and weight and age else None,
        include_photo=request.form.get("include_photo") == "yes",
        lang=g.lang, profile=profile,
    )
    name = f"FaceSkin_Report_{datetime.date.today():%Y-%m-%d}.pdf"
    return send_file(pdf, mimetype="application/pdf", as_attachment=True, download_name=name)


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html", ttl=config.SESSION_TTL_MINUTES)


@app.route("/settings", methods=["GET", "POST"])
def settings():
    if request.method == "POST":
        return accounts.apply_language(request.form.get("language"), url_for("settings"))
    return render_template("settings.html", models=model_status())


@app.route("/api/status")
def api_status():
    return jsonify(models=model_status(), food_data=diet.data_available())


# ---------------------------------------------------------------- errors
@app.errorhandler(HTTPException)
def http_error(error):
    message = error.description
    if error.code == 413:
        message = f"The file is too large. The limit is {config.MAX_UPLOAD_MB} MB."
    if request.path == "/analyse":
        return jsonify(errors=[message]), error.code
    return render_template("error.html", code=error.code, message=message), error.code


@app.errorhandler(Exception)
def unexpected_error(error):
    log.exception("Unexpected error")
    return render_template("error.html", code=500,
                           message="Something went wrong. Please try again."), 500


import accounts  # noqa: E402  (registered after the app and its helpers exist)

app.register_blueprint(accounts.bp)


@app.cli.command("send-reminders")
def send_reminders_command():
    """Send every reminder that is due now (run this from a scheduler, or use worker.py)."""
    from modules import reminders
    print(reminders.process_due())


@app.cli.command("email-status")
def email_status_command():
    """Show the mail settings (never the password) and whether real sending is switched on."""
    from modules import mailer
    for key, value in mailer.status().items():
        print(f"{key}: {value}")


@app.cli.command("send-test-email")
@click.option("--to", required=True, help="The test recipient you approved.")
@click.option("--confirm", is_flag=True, help="Required. Without it nothing is sent.")
def send_test_email_command(to, confirm):
    """Send ONE test e-mail over SMTP. Refuses in preview mode and without --confirm."""
    from modules import mailer
    if not confirm:
        print("Nothing sent. Add --confirm once you have approved the sender and this recipient.")
        return
    try:
        mailer.send_test(to)
    except mailer.MailError as error:
        print("Not sent:", error)
        raise SystemExit(1)
    print("Test e-mail handed to the mail server.")


@app.cli.command("send-day7-test")
@click.option("--to", required=True, help="The test recipient you approved.")
@click.option("--lang", default="en", help="en, ta, hi or te.")
@click.option("--confirm", is_flag=True, help="Required. Without it nothing is sent.")
def send_day7_test_command(to, lang, confirm):
    """Send ONE real Day-7 reminder as a marked test. No plan, reminder job or date is changed."""
    from modules import i18n, mailer
    if not confirm:
        print("Nothing sent. Add --confirm once you have approved the sender and this recipient.")
        return
    try:
        subject = mailer.send_day7_test(to, i18n.normalise(lang))
    except mailer.MailError as error:
        print("Not sent:", error)
        raise SystemExit(1)
    print("Day-7 test e-mail handed to the mail server. Subject:", subject)


def ensure_schema() -> None:
    """Create or upgrade the user database with the Alembic migrations in migrations/."""
    from flask_migrate import upgrade
    config.INSTANCE_DIR.mkdir(exist_ok=True)
    if not (config.BASE_DIR / "migrations" / "env.py").exists():
        return                      # first-time setup: run `flask db init` (see documentation)
    with app.app_context():
        upgrade()


def warm_up() -> None:
    try:
        face_landmarks.warm_up()
    except Exception:
        log.warning("Face landmark model could not be preloaded", exc_info=True)


ensure_schema()

if __name__ == "__main__":
    threading.Thread(target=warm_up, daemon=True).start()
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
