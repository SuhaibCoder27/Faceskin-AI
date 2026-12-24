"""Accounts: register, sign in, verify e-mail, reset password, profile, saved plans and reminders."""
import datetime as dt
import hashlib
import re
import secrets
from urllib.parse import urlparse

from flask import (Blueprint, abort, current_app, flash, g, jsonify, make_response, redirect, render_template,
                   request, send_file, session, url_for)
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

import config
from extensions import db
from models import EmailDeliveryRecord, LoginAttempt, User, WellnessPlan
from modules import adapt, clock, mailer, plans, reminders, session_store, tokens
from modules.i18n import LANGUAGES, normalise, translate

bp = Blueprint("account", __name__)
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
# A real hash of a throwaway password, so unknown e-mails cost the same time as wrong passwords.
_DUMMY_HASH = generate_password_hash(secrets.token_hex(8))


def T(text, **kw):
    return translate(text, getattr(g, "lang", "en"), **kw)


# ---------------------------------------------------------------- helpers
def safe_next(target):
    """Only same-site paths are allowed as a redirect target after sign-in."""
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return None
    parsed = urlparse(target)
    return target if not parsed.scheme and not parsed.netloc else None


def client_key() -> str:
    return "ip:" + (request.remote_addr or "?")


def email_key(email: str) -> str:
    return "email:" + hashlib.sha256(email.encode()).hexdigest()[:24]


def too_many(*keys) -> bool:
    since = clock.utcnow() - dt.timedelta(minutes=config.LOGIN_WINDOW_MINUTES)
    return any(LoginAttempt.query.filter(LoginAttempt.key == k, LoginAttempt.created_at >= since).count()
               >= config.LOGIN_MAX_FAILURES for k in keys)


def record_failure(*keys) -> None:
    for k in keys:
        db.session.add(LoginAttempt(key=k))
    LoginAttempt.query.filter(LoginAttempt.created_at < clock.utcnow() - dt.timedelta(days=1)).delete()
    db.session.commit()


def check_password_rules(password: str, email: str = ""):
    if len(password) < config.PASSWORD_MIN_LENGTH:
        return T("Password must be at least {n} characters.", n=config.PASSWORD_MIN_LENGTH)
    if password.isdigit() or password.lower() == email.lower() or len(set(password)) < 4:
        return T("Choose a password that is harder to guess.")
    return None


def verify_link(user) -> str:
    return f"{config.APP_BASE_URL}/verify/{tokens.make('verify', user.id, user.email)}"


def send_verification(user):
    record = mailer.send("verify", user.email, user.id, user.language, name=user.first_name, link=verify_link(user))
    return record


def reset_link(user) -> str:
    # The password hash is part of the token, so it stops working the moment the password changes (single use).
    return f"{config.APP_BASE_URL}/reset/{tokens.make('reset', user.id, user.password_hash[-16:])}"


def start_session(user, remember=False) -> None:
    """Sign in, keeping only the language and the visitor's current in-memory analysis."""
    keep = {k: session[k] for k in ("sid", "language") if k in session}
    session.clear()
    session.update(keep)
    session["csrf"] = secrets.token_hex(16)
    session["language"] = user.language
    login_user(user, remember=remember, duration=dt.timedelta(days=config.REMEMBER_DAYS))
    user.last_login_at = clock.utcnow()
    db.session.commit()


def landing(user=None):
    """Where a signed-in person goes: the homepage, or the confirmation screen if the e-mail is unconfirmed."""
    user = user or current_user
    return url_for("index") if user.verified else url_for("account.pending")


def dev_preview_link(link: str):
    """In preview mode, on this computer only, show the link that would have been e-mailed."""
    if mailer.mode() == "preview" and request.remote_addr in ("127.0.0.1", "::1"):
        return link
    return None


def timezones() -> list:
    names = ["Asia/Kolkata", "Asia/Dubai", "Asia/Singapore", "Asia/Colombo", "Europe/London", "Europe/Berlin",
             "America/New_York", "America/Chicago", "America/Los_Angeles", "Australia/Sydney", "UTC"]
    return names


# ---------------------------------------------------------------- language
def apply_language(lang, target):
    """Remember the language: in the session and a cookie (visitors), and on the account when signed in."""
    lang = normalise(lang)
    session["language"] = lang
    if current_user.is_authenticated:
        current_user.language = lang
        db.session.commit()
    response = make_response(redirect(target))
    response.set_cookie("fs_lang", lang, max_age=365 * 86400, samesite="Lax", httponly=True,
                        secure=config.COOKIE_SECURE)
    return response


@bp.route("/language", methods=["POST"])
def set_language():
    target = safe_next(request.form.get("next")) or (request.referrer and safe_next(urlparse(request.referrer).path)) or "/"
    return apply_language(request.form.get("language"), target)


# ---------------------------------------------------------------- register / sign in
@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(landing())
    form = request.form
    if request.method == "POST":
        name = " ".join(form.get("full_name", "").split())[:120]
        email = form.get("email", "").strip().lower()
        password, confirm = form.get("password", ""), form.get("confirm", "")
        lang = normalise(form.get("language"))
        errors = []
        if len(name) < 2:
            errors.append(T("Please enter your full name."))
        if not EMAIL_RE.match(email) or len(email) > 254:
            errors.append(T("Please enter a valid e-mail address."))
        problem = check_password_rules(password, email)
        if problem:
            errors.append(problem)
        elif password != confirm:
            errors.append(T("The two passwords do not match."))
        if form.get("privacy") != "yes":
            errors.append(T("Please confirm that you have read the privacy information."))
        if not errors and User.query.filter_by(email=email).first():
            errors.append(T("This e-mail cannot be used to create a new account. Try signing in or resetting your password."))
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("account/register.html", form=form, languages=LANGUAGES), 400
        user = User(email=email, full_name=name, language=lang, password_hash=generate_password_hash(password),
                    privacy_ack_at=clock.utcnow())
        db.session.add(user)
        db.session.flush()
        prefs = plans.preferences_for(user)
        prefs.reminders_enabled = form.get("reminders") == "yes"
        db.session.commit()
        try:
            record = send_verification(user)
        except mailer.MailError:
            flash(T("Your account was created, but the confirmation e-mail could not be sent. You can ask for it again after signing in."), "warning")
        start_session(user)
        session["verify_preview"] = verify_link(user) if mailer.mode() == "preview" else None
        flash(T("Welcome! Your account is ready. Please confirm your e-mail address to continue."), "success")
        return redirect(url_for("account.pending"))
    return render_template("account/register.html", form=form, languages=LANGUAGES)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(landing())
    nxt = request.values.get("next", "")
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        keys = (email_key(email), client_key())
        if too_many(*keys):
            flash(T("Too many attempts. Please wait {n} minutes and try again.", n=config.LOGIN_WINDOW_MINUTES), "danger")
            return render_template("account/login.html", next=nxt, email=email), 429
        user = User.query.filter_by(email=email).first()
        ok = check_password_hash(user.password_hash if user else _DUMMY_HASH, password)
        if not (user and ok):
            record_failure(*keys)
            flash(T("The e-mail or password is not correct."), "danger")      # the same message for both cases
            return render_template("account/login.html", next=nxt, email=email), 401
        LoginAttempt.query.filter_by(key=email_key(email)).delete()
        db.session.commit()
        start_session(user, remember=request.form.get("remember") == "yes")
        if not user.verified:
            return redirect(url_for("account.pending"))
        return redirect(safe_next(nxt) or url_for("index"))
    return render_template("account/login.html", next=nxt, email="")


@bp.route("/logout", methods=["POST"])
def logout():
    sid = session.get("sid")
    lang = session.get("language")
    logout_user()
    if sid:
        session_store.delete(sid)           # the in-memory photo and answers go too
    session.clear()
    session["_remember"] = "clear"           # logout_user() asked for this, but clearing the session dropped it: the cookie must go
    if lang:
        session["language"] = lang
    flash(T("You have been signed out."), "success")
    return redirect(url_for("account.login"))


@bp.route("/verify/<token>")
def verify(token):
    found = tokens.read("verify", token, config.VERIFY_TOKEN_HOURS * 3600)
    user = db.session.get(User, found[0]) if found else None
    if not user or user.email != found[1]:
        flash(T("This confirmation link is not valid or has expired."), "danger")
        return redirect(url_for("account.login"))
    if not user.verified:
        user.email_verified_at = clock.utcnow()
        db.session.commit()
    flash(T("Your e-mail address is confirmed."), "success")
    return redirect(url_for("index") if current_user.is_authenticated else url_for("account.login"))


@bp.route("/verify/resend", methods=["POST"])
@login_required
def resend_verification():
    if not current_user.verified:
        key = "resend:" + str(current_user.id)
        if too_many(key):
            flash(T("Too many attempts. Please wait {n} minutes and try again.", n=config.LOGIN_WINDOW_MINUTES), "danger")
        else:
            record_failure(key)
            try:
                send_verification(current_user)
                flash(T("A new confirmation e-mail has been prepared."), "success")
                session["verify_preview"] = verify_link(current_user) if mailer.mode() == "preview" else None
            except mailer.MailError:
                flash(T("The e-mail could not be sent. Please try again later."), "warning")
    return redirect(landing())


@bp.route("/verify-pending")
@login_required
def pending():
    """Shown to a signed-in account whose e-mail address is not confirmed yet."""
    if current_user.verified:
        return redirect(url_for("index"))
    return render_template("account/pending.html", verify_preview=session.get("verify_preview"))


@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    preview = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        keys = ("forgot:" + client_key(), "forgot:" + email_key(email))
        if too_many(*keys):
            flash(T("Too many attempts. Please wait {n} minutes and try again.", n=config.LOGIN_WINDOW_MINUTES), "danger")
            return render_template("account/forgot.html"), 429
        record_failure(*keys)
        user = User.query.filter_by(email=email).first()
        if user:
            try:
                mailer.send("reset", user.email, user.id, user.language, name=user.first_name, link=reset_link(user))
                preview = dev_preview_link(reset_link(user))
            except mailer.MailError:
                pass
        flash(T("If an account exists for that e-mail, a reset link has been sent."), "success")   # same answer either way
        return render_template("account/forgot.html", sent=True, preview=preview)
    return render_template("account/forgot.html")


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset(token):
    found = tokens.read("reset", token, config.RESET_TOKEN_MINUTES * 60)
    user = db.session.get(User, found[0]) if found else None
    if not user or user.password_hash[-16:] != found[1]:
        flash(T("This reset link is not valid or has expired. Please ask for a new one."), "danger")
        return redirect(url_for("account.forgot"))
    if request.method == "POST":
        password, confirm = request.form.get("password", ""), request.form.get("confirm", "")
        problem = check_password_rules(password, user.email) or (T("The two passwords do not match.") if password != confirm else None)
        if problem:
            flash(problem, "danger")
            return render_template("account/reset.html", token=token), 400
        user.password_hash = generate_password_hash(password)
        db.session.commit()
        flash(T("Your password was changed. Please sign in."), "success")
        return redirect(url_for("account.login"))
    return render_template("account/reset.html", token=token)


# ---------------------------------------------------------------- dashboard and plan
@bp.route("/account")
@login_required
def home():
    plan = plans.active_plan(current_user)
    data = plans.visitor_data(current_user, session.get("sid", ""))
    can_create = bool(data["profile"].get("questionnaire_done"))
    ctx = dict(plan=plan, can_create=can_create, history=[p for p in current_user.plans if not plan or p.id != plan.id],
               prefs=plans.preferences_for(current_user), verify_preview=session.get("verify_preview"))
    if plan:
        prog = plans.progress(plan)
        n = prog["today_n"]
        shown = min(max(n, 1), 7)
        try:
            shown = int(request.args.get("day", shown))
        except ValueError:
            pass
        shown = min(max(shown, 1), 7)
        ctx.update(prog=prog, shown=shown, day=prog["days"][shown - 1],
                   next_reminder=next_reminder(plan), review_due=n >= 7)
    return render_template("account/home.html", **ctx)


def next_reminder(plan):
    from models import EmailReminderJob
    return EmailReminderJob.query.filter_by(plan_id=plan.id, kind="day7", status="pending").first()


@bp.route("/plan/create", methods=["POST"])
@login_required
def plan_create():
    """Save the plan from the answers in this browser session. Replaces the current plan only when confirmed."""
    data = plans.visitor_data(current_user, session.get("sid", ""))
    profile = data["profile"]
    if not profile.get("questionnaire_done"):
        flash(T("Please answer the questionnaire first."), "warning")
        return redirect(url_for("questions"))
    current_plan = plans.active_plan(current_user)
    if current_plan and plans.day_number(current_plan) <= 7 and request.form.get("confirm") != "yes":
        flash(T("Please confirm that you want to replace your current plan."), "warning")
        return redirect(url_for("account.home"))
    plans.create_plan(current_user, data["analysis"], profile)
    flash(T("Your seven-day plan is saved. Day 1 is today."), "success")
    return redirect(url_for("account.home"))


@bp.route("/plan/activity/<int:activity_id>", methods=["POST"])
@login_required
def activity_toggle(activity_id):
    state = request.form.get("state")
    if state in ("skipped", "unsuitable"):
        done, chosen = False, state
    elif state == "clear":
        done, chosen = False, None
    else:
        done = request.form.get("done", request.headers.get("X-Done", "")) in ("1", "yes", "true")
        chosen = "done" if done else None
    try:
        activity = plans.set_state(current_user, activity_id, chosen)
    except plans.PlanError as error:
        if request.headers.get("X-Requested-With") == "fetch":
            return jsonify(error=T(str(error))), 409
        flash(T(str(error)), "warning")
        return redirect(url_for("account.home"))
    if activity is None:
        abort(404)
    if request.headers.get("X-Requested-With") == "fetch":
        p = plans.progress(activity.plan)
        day = p["days"][activity.day_number - 1]
        return jsonify(done=done, day_percent=day["percent"], day_done=day["done"], day_total=day["total"],
                       week_percent=p["percent"], week_done=p["done"], week_total=p["total"])
    return redirect(url_for("account.home", day=activity.day_number))


def own_plan(plan_id) -> WellnessPlan:
    plan = WellnessPlan.query.filter_by(id=plan_id, user_id=current_user.id).first()
    if plan is None:
        abort(404)
    return plan


@bp.route("/plan/<int:plan_id>")
@login_required
def plan_view(plan_id):
    plan = own_plan(plan_id)
    return render_template("account/plan.html", plan=plan, prog=plans.progress(plan))


@bp.route("/plan/<int:plan_id>/review", methods=["GET", "POST"])
@login_required
def plan_review(plan_id):
    plan = own_plan(plan_id)
    if request.method == "POST":
        if plan.status == "active":
            plans.close_plan(plan, request.form.get("feedback"), adapt.parse_feedback(request.form))
        flash(T("Your review is saved."), "success")
        return redirect(url_for("account.plan_review", plan_id=plan.id))
    prefs = plans.preferences_for(current_user)
    return render_template("account/review.html", plan=plan, rev=plans.review(plan), prefs=prefs,
                           ready_to_review=plans.day_number(plan) >= 7 or plan.status != "active")


@bp.route("/plan/next", methods=["POST"])
@login_required
def plan_next():
    """Day-7 renewal: a new plan is made only after the user confirms, from their current answers."""
    if request.form.get("confirm") != "yes":
        flash(T("Please confirm that you want to generate your next seven-day plan."), "warning")
        return redirect(request.referrer and safe_next(urlparse(request.referrer).path) or url_for("account.home"))
    old = plans.active_plan(current_user)
    if old:
        plans.close_plan(old)
    data = plans.visitor_data(current_user, session.get("sid", ""))
    profile = data["profile"] if data["profile"].get("questionnaire_done") else None
    if profile is None and current_user.profile and current_user.profile.data.get("questionnaire_done"):
        profile = dict(current_user.profile.data)
    if profile is None:
        flash(T("Please answer the questionnaire first."), "warning")
        return redirect(url_for("questions"))
    profile, adjustments = plans.adjusted_profile(current_user, profile)
    plans.create_plan(current_user, data["analysis"], profile, adjustments)
    session_store.update(session.get("sid", ""), profile=profile) if session.get("sid") else None
    flash(T("Your next seven-day plan is ready. Day 1 is today."), "success")
    return redirect(url_for("account.home"))


@bp.route("/plan/<int:plan_id>/report", methods=["POST"])
@login_required
def plan_report(plan_id):
    from modules import report_generator
    plan = own_plan(plan_id)
    pdf = report_generator.create_saved_plan_report(plan, current_user)
    return send_file(pdf, mimetype="application/pdf", as_attachment=True,
                     download_name=f"FaceSkin_Plan_{plan.start_date:%Y-%m-%d}.pdf")


# ---------------------------------------------------------------- profile, notifications, deletion
@bp.route("/account/profile", methods=["GET", "POST"])
@login_required
def profile():
    prefs = plans.preferences_for(current_user)
    if request.method == "POST":
        name = " ".join(request.form.get("full_name", "").split())[:120]
        tz = request.form.get("timezone", prefs.timezone)
        time_text = request.form.get("reminder_time", prefs.reminder_time)
        errors = []
        if len(name) < 2:
            errors.append(T("Please enter your full name."))
        if not clock.valid_timezone(tz):
            errors.append(T("Please choose a valid timezone."))
        if not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", time_text):
            errors.append(T("Please enter the reminder time as hours and minutes."))
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("account/profile.html", prefs=prefs, languages=LANGUAGES, timezones=timezones()), 400
        current_user.full_name = name
        current_user.language = normalise(request.form.get("language"))
        session["language"] = current_user.language
        prefs.timezone, prefs.reminder_time = tz, time_text
        prefs.reminders_enabled = request.form.get("reminders") == "yes"
        reminders.sync_user(current_user)
        db.session.commit()
        flash(T("Your profile is saved."), "success")
        return redirect(url_for("account.profile"))
    return render_template("account/profile.html", prefs=prefs, languages=LANGUAGES, timezones=timezones())


@bp.route("/account/password", methods=["POST"])
@login_required
def change_password():
    current, new, confirm = (request.form.get(k, "") for k in ("current", "password", "confirm"))
    problem = None
    if not check_password_hash(current_user.password_hash, current):
        problem = T("Your current password is not correct.")
    else:
        problem = check_password_rules(new, current_user.email) or (T("The two passwords do not match.") if new != confirm else None)
    if problem:
        flash(problem, "danger")
    else:
        current_user.password_hash = generate_password_hash(new)
        db.session.commit()
        flash(T("Your password was changed."), "success")
    return redirect(url_for("account.profile"))


@bp.route("/account/delete", methods=["POST"])
@login_required
def delete_account():
    if not check_password_hash(current_user.password_hash, request.form.get("password", "")) \
            or request.form.get("confirm") != "yes":
        flash(T("Your password is needed, and the box must be ticked, to delete your account."), "danger")
        return redirect(url_for("account.profile"))
    user = db.session.get(User, current_user.id)
    sid = session.get("sid")
    logout_user()
    plans.delete_account(user)
    if sid:
        session_store.delete(sid)
    session.clear()
    flash(T("Your account and all of its data were deleted."), "success")
    return redirect(url_for("account.login"))


@bp.route("/unsubscribe/<token>", methods=["GET", "POST"])
def unsubscribe(token):
    found = tokens.read("unsub", token, 365 * 86400)
    user = db.session.get(User, found[0]) if found else None
    if not user:
        flash(T("This link is not valid."), "danger")
        return redirect(url_for("account.login"))
    if request.method == "POST":
        prefs = plans.preferences_for(user)
        prefs.reminders_enabled = False
        reminders.sync_user(user)
        db.session.commit()
        return render_template("account/unsubscribe.html", done=True)
    return render_template("account/unsubscribe.html", done=False, token=token)
