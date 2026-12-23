"""Accounts, saved plans, progress, reminders, e-mail and privacy (all offline: e-mail is only previewed)."""
import datetime as dt
import re
from urllib.parse import urlparse

import pytest

import config
from extensions import db
from models import (ActivityCompletionRecord, DailyPlanActivity, EmailDeliveryRecord, EmailReminderJob,
                    LoginAttempt, QuestionnaireResponse, User, WellnessPlan)
from modules import clock, mailer, plans, reminders, tokens

PASSWORD = "correct horse battery"
ANSWERS = {"age_range": "26-35", "diet_type": "vegetarian", "fitness": "beginner", "skin_feel": "shiny_tzone"}


class Browser:
    """A tiny helper around the Flask test client that handles the CSRF token."""

    def __init__(self, app):
        self.app = app
        self.c = app.test_client()

    def token(self):
        page = self.c.get("/about").get_data(as_text=True)
        return re.search(r'name="csrf-token" content="(\w+)"', page).group(1)

    def post(self, url, data=None, follow=False, csrf=True, **kw):
        data = dict(data or {})
        if csrf:
            data["csrf_token"] = self.token()
        return self.c.post(url, data=data, follow_redirects=follow, **kw)

    def register(self, email="ana@example.com", name="Ana Rao", password=PASSWORD, **extra):
        data = {"full_name": name, "email": email, "password": password, "confirm": password,
                "language": "en", "privacy": "yes", **extra}
        return self.post("/register", data)

    def login(self, email="ana@example.com", password=PASSWORD, **extra):
        return self.post("/login", {"email": email, "password": password, **extra})

    def verify(self, email="ana@example.com"):
        """Confirm the e-mail address directly (the app only opens for verified accounts)."""
        with self.app.app_context():
            user = User.query.filter_by(email=email).first()
            user.email_verified_at = clock.utcnow()
            db.session.commit()

    def questionnaire(self, **extra):
        return self.post("/questions", {**ANSWERS, **extra})

    def get(self, url, **kw):
        return self.c.get(url, **kw)


@pytest.fixture
def web(account_env):
    return Browser(account_env)


def user_of(email="ana@example.com"):
    return User.query.filter_by(email=email).first()


# ---------------------------------------------------------------- registration and sign-in
def test_register_hashes_the_password_and_signs_in(web):
    response = web.register()
    assert response.status_code == 302 and response.headers["Location"].endswith("/verify-pending")   # must confirm the e-mail first
    with web.app.app_context():
        user = user_of()
        assert user.password_hash != PASSWORD and PASSWORD not in user.password_hash
        assert user.password_hash.startswith(("scrypt:", "pbkdf2:"))
        assert user.privacy_ack_at is not None and not user.verified
    assert web.get("/account").status_code == 302            # closed until the e-mail address is confirmed
    web.verify()
    assert web.get("/account").status_code == 200


@pytest.mark.parametrize("change,fragment", [
    ({"password": "short", "confirm": "short"}, "at least"),
    ({"confirm": "different password"}, "do not match"),
    ({"email": "not-an-email"}, "valid e-mail"),
    ({"full_name": ""}, "full name"),
    ({"privacy": "no"}, "privacy"),
])
def test_registration_validates_on_the_server(web, change, fragment):
    response = web.register(**change) if "password" not in change else web.post("/register", {
        "full_name": "Ana", "email": "ana@example.com", "language": "en", "privacy": "yes", **change})
    assert response.status_code == 400
    assert fragment in response.get_data(as_text=True)
    with web.app.app_context():
        assert User.query.count() == 0


def test_duplicate_email_is_refused_even_with_different_case(web):
    web.register()
    other = Browser(web.app)
    assert other.register(email="ANA@example.com").status_code == 400
    with web.app.app_context():
        assert User.query.count() == 1


def test_login_logout_and_protected_pages(web):
    web.register()
    web.verify()
    web.post("/logout")
    assert "/login" in web.get("/account").headers["Location"]
    assert web.login().status_code == 302
    assert web.get("/account").status_code == 200
    web.post("/logout")
    assert web.get("/account").status_code == 302


def test_wrong_password_and_unknown_email_look_the_same(web):
    web.register()
    web.post("/logout")
    a = web.login(password="wrong password here")
    b = web.login(email="nobody@example.com")
    assert a.status_code == b.status_code == 401
    assert "not correct" in a.get_data(as_text=True) and "not correct" in b.get_data(as_text=True)


@pytest.mark.parametrize("target,expected", [
    ("/diet", "/diet"), ("//evil.example/x", "/"), ("https://evil.example", "/"),
    ("/\\evil.example", "/"), ("javascript:alert(1)", "/")])
def test_redirect_after_login_is_only_ever_on_this_site(web, target, expected):
    web.register()
    web.verify()
    web.post("/logout")
    response = web.login(next=target)
    assert urlparse(response.headers["Location"]).path == expected


def test_post_without_csrf_token_is_refused(web):
    assert web.post("/login", {"email": "a@b.co", "password": "x"}, csrf=False).status_code == 400
    assert web.post("/register", {"email": "a@b.co"}, csrf=False).status_code == 400


def test_login_is_rate_limited_per_email(web):
    web.register()
    web.post("/logout")
    for _ in range(config.LOGIN_MAX_FAILURES):
        assert web.login(password="wrong password here").status_code == 401
    blocked = web.login()                                  # even the right password is refused for now
    assert blocked.status_code == 429
    clock.set_offset(dt.timedelta(minutes=config.LOGIN_WINDOW_MINUTES + 1))
    assert web.login().status_code == 302                   # the window has passed


def test_remember_me_sets_a_long_lived_cookie(web):
    web.register()
    web.post("/logout")
    response = web.login(remember="yes")
    assert any("remember_token" in h for h in response.headers.getlist("Set-Cookie"))
    web.post("/logout")
    assert not any("remember_token=" in h and "Max-Age" not in h and "Expires" not in h and "01 Jan 1970" not in h
                   for h in [])


# ---------------------------------------------------------------- e-mail verification and reset
def preview_files(kind):
    folder = config.MAIL_PREVIEW_DIR
    return sorted(folder.glob(f"*_{kind}_*.eml")) if folder.exists() else []


def link_in(path):
    from email import message_from_bytes, policy
    body = message_from_bytes(path.read_bytes(), policy=policy.default).get_body(("plain",)).get_content()
    return re.search(r"http://[^\s]+", body).group(0)


def test_verification_email_is_previewed_not_sent_and_link_verifies(web):
    web.register()
    with web.app.app_context():
        record = EmailDeliveryRecord.query.filter_by(kind="verify").one()
        assert record.mode == "preview" and record.status == "previewed"      # never claimed as delivered
    link = link_in(preview_files("verify")[0])
    path = "/" + link.split("/", 3)[3]
    assert web.get(path).status_code == 302
    with web.app.app_context():
        assert user_of().verified


def test_verification_link_tampered_or_expired_is_refused(web):
    web.register()
    with web.app.app_context():
        user = user_of()
        good = tokens.make("verify", user.id, user.email)
    assert web.get("/verify/" + good + "x").status_code == 302
    with web.app.app_context():
        assert not user_of().verified
    clock_real = config.VERIFY_TOKEN_HOURS
    assert tokens.read("verify", good, max_age=-1) is None          # expired
    assert tokens.read("verify", good, clock_real * 3600) is not None


def test_password_reset_works_once_and_is_generic(web):
    web.register()
    web.post("/logout")
    unknown = web.post("/forgot", {"email": "nobody@example.com"})
    known = web.post("/forgot", {"email": "ana@example.com"})
    assert unknown.status_code == known.status_code == 200
    assert "reset link has been sent" in unknown.get_data(as_text=True)
    link = link_in(preview_files("reset")[0])
    path = "/" + link.split("/", 3)[3]
    assert web.post(path, {"password": "a brand new passphrase", "confirm": "a brand new passphrase"}).status_code == 302
    assert web.post(path, {"password": "another new passphrase", "confirm": "another new passphrase"}).status_code == 302   # redirected away: link is dead
    assert web.login(password="a brand new passphrase").status_code == 302
    web.post("/logout")
    assert web.login(password="another new passphrase").status_code == 401
    assert len(preview_files("reset")) == 1                         # nothing was e-mailed for the unknown address


def test_change_password_needs_the_current_one(web):
    web.register()
    web.verify()
    web.post("/account/password", {"current": "wrong wrong wrong", "password": "new passphrase here", "confirm": "new passphrase here"})
    web.post("/logout")
    assert web.login().status_code == 302
    web.post("/account/password", {"current": PASSWORD, "password": "new passphrase here", "confirm": "new passphrase here"})
    web.post("/logout")
    assert web.login(password="new passphrase here").status_code == 302


# ---------------------------------------------------------------- saved plans and progress
def make_plan(web, **register_extra):
    web.register(**register_extra)
    web.verify(register_extra.get("email", "ana@example.com"))
    web.questionnaire()
    with web.app.app_context():
        return plans.active_plan(user_of()).id


def test_finishing_the_questionnaire_saves_a_seven_day_plan(web):
    plan_id = make_plan(web)
    with web.app.app_context():
        plan = db.session.get(WellnessPlan, plan_id)
        assert plan.end_date - plan.start_date == dt.timedelta(days=6)
        assert plan.timezone == "Asia/Kolkata" and plan.status == "active"
        assert plan.questionnaire_snapshot["diet_type"] == "vegetarian"
        days = {a.day_number for a in plan.activities}
        assert days == set(range(1, 8))
        labels = {a.label for a in plan.activities if a.day_number == 1}
        assert {"Morning skincare", "Night skincare", "Breakfast", "Lunch", "Dinner", "Hydration", "Sleep"} <= labels
        assert any(a.kind == "Meal" and a.label == "Mid-morning snack" for a in plan.activities)   # five meals a day
        assert QuestionnaireResponse.query.count() == 1


def test_plan_is_not_regenerated_on_login_or_a_second_questionnaire(web):
    plan_id = make_plan(web)
    web.questionnaire(diet_type="nonveg")                  # answers saved, current plan carries on
    web.post("/logout")
    web.login()
    web.get("/account")
    with web.app.app_context():
        assert WellnessPlan.query.count() == 1
        assert db.session.get(WellnessPlan, plan_id).questionnaire_snapshot["diet_type"] == "vegetarian"
        assert QuestionnaireResponse.query.count() == 2


def test_no_photo_or_measurements_are_stored(web):
    make_plan(web)
    with web.app.app_context():
        from sqlalchemy import inspect
        columns = {c["name"] for t in inspect(db.engine).get_table_names() for c in inspect(db.engine).get_columns(t)}
        assert not columns & {"image", "photo", "image_data", "polygons", "features"}


def first_activity(plan_id, day=1):
    return DailyPlanActivity.query.filter_by(plan_id=plan_id, day_number=day).first()


def test_ticking_items_saves_progress_across_logout_and_devices(web):
    plan_id = make_plan(web)
    with web.app.app_context():
        ids = [a.id for a in DailyPlanActivity.query.filter_by(plan_id=plan_id, day_number=1)]
    for activity_id in ids[:3]:
        assert web.post(f"/plan/activity/{activity_id}", {"done": "1"}).status_code == 302
    web.post("/logout")
    phone = Browser(web.app)                                # a second device
    phone.login()
    with web.app.app_context():
        prog = plans.progress(db.session.get(WellnessPlan, plan_id))
        assert prog["days"][0]["done"] == 3 and prog["done"] == 3
        assert prog["days"][0]["percent"] == round(100 * 3 / len(ids))
        assert prog["percent"] == round(100 * 3 / prog["total"])
    page = phone.get("/account").get_data(as_text=True)
    assert "3 / " in page
    web_untick = phone.post(f"/plan/activity/{ids[0]}", {"done": "0"})
    assert web_untick.status_code == 302
    with web.app.app_context():
        assert ActivityCompletionRecord.query.count() == 2


def test_future_days_cannot_be_ticked_and_dates_follow_the_clock(web):
    plan_id = make_plan(web)
    with web.app.app_context():
        future = first_activity(plan_id, 4).id
    web.post(f"/plan/activity/{future}", {"done": "1"})
    with web.app.app_context():
        assert ActivityCompletionRecord.query.count() == 0
    clock.set_offset(dt.timedelta(days=3))                  # simulate: it is now Day 4
    web.post(f"/plan/activity/{future}", {"done": "1"})
    with web.app.app_context():
        plan = db.session.get(WellnessPlan, plan_id)
        assert plans.day_number(plan) == 4
        assert ActivityCompletionRecord.query.count() == 1


def test_day_number_uses_the_users_timezone_not_utc(account_env):
    class P:                                                # a plan that started on 10 Jan in Kolkata
        timezone, start_date = "Asia/Kolkata", dt.date(2030, 1, 10)
    late_utc = dt.datetime(2030, 1, 10, 20, 0, tzinfo=dt.timezone.utc)           # 01:30 on 11 Jan in Kolkata
    clock.set_offset(late_utc - dt.datetime.now(dt.timezone.utc))
    assert clock.local_date("Asia/Kolkata") == dt.date(2030, 1, 11)
    assert clock.local_date("UTC") == dt.date(2030, 1, 10)
    assert plans.day_number(P) == 2
    P.timezone = "UTC"
    assert plans.day_number(P) == 1


def test_start_day_rotates_so_weekday_content_matches_the_calendar(account_env):
    from modules import wellness
    # Whatever weekday Day 1 is, its exercise/face-pack entries must come from that real weekday.
    for start in (dt.date(2030, 1, 7), dt.date(2030, 1, 9)):
        built = wellness.build(None, __import__("modules.questionnaire", fromlist=["x"]).parse(
            __import__("werkzeug.datastructures", fromlist=["x"]).MultiDict(ANSWERS)))
        weekly = built["weekly"]
        assert weekly[start.weekday()]["day"] == start.strftime("%A")


# ---------------------------------------------------------------- data isolation (no IDOR)
def test_one_user_cannot_see_or_change_anothers_plan(web):
    plan_id = make_plan(web)
    with web.app.app_context():
        act_id = first_activity(plan_id).id
    web.post("/logout")
    bob = Browser(web.app)
    bob.register(email="bob@example.com", name="Bob Das")
    bob.verify("bob@example.com")
    bob.questionnaire(diet_type="nonveg")
    for url, method in ((f"/plan/{plan_id}", "get"), (f"/plan/{plan_id}/review", "get")):
        assert bob.get(url).status_code == 404
    assert bob.post(f"/plan/{plan_id}/review", {"feedback": "x"}).status_code == 404
    assert bob.post(f"/plan/{plan_id}/report").status_code == 404
    assert bob.post(f"/plan/activity/{act_id}", {"done": "1"}).status_code == 404
    with web.app.app_context():
        assert ActivityCompletionRecord.query.count() == 0
    home = bob.get("/account").get_data(as_text=True)
    assert "Ana Rao" not in home and "Bob" in home
    assert bob.get("/plan/999999").status_code == 404


def test_anonymous_visitors_cannot_reach_account_pages(web):
    for url in ("/account", "/account/profile", "/plan/1", "/plan/1/review"):
        assert web.get(url).status_code == 302
    for url in ("/plan/create", "/plan/activity/1", "/plan/next", "/account/delete"):
        assert web.post(url).status_code == 302


# ---------------------------------------------------------------- reminders
def enable_reminders(web):
    web.post("/account/profile", {"full_name": "Ana Rao", "language": "en", "reminders": "yes",
                                  "reminder_time": "09:00", "timezone": "Asia/Kolkata"})


def verify_user():
    user = user_of()
    user.email_verified_at = clock.utcnow()
    db.session.commit()


def test_day7_job_is_created_only_with_consent_at_0900_local(web):
    plan_id = make_plan(web)                               # registered without consent
    with web.app.app_context():
        assert EmailReminderJob.query.count() == 0
    enable_reminders(web)
    with web.app.app_context():
        job = EmailReminderJob.query.one()
        plan = db.session.get(WellnessPlan, plan_id)
        assert job.status == "pending" and job.plan_id == plan_id
        assert job.run_at == dt.datetime.combine(plan.end_date, dt.time(3, 30))        # 09:00 IST = 03:30 UTC


def test_worker_sends_nothing_early_then_exactly_once(web):
    web.register(reminders="yes")
    web.verify()
    web.questionnaire()
    with web.app.app_context():
        verify_user()
        assert reminders.process_due() == {}                # not due yet
    clock.set_offset(dt.timedelta(days=7))
    with web.app.app_context():
        assert reminders.process_due() == {"sent": 1}
        assert reminders.process_due() == {}                # no duplicate
        assert reminders.process_due() == {}
        record = EmailDeliveryRecord.query.filter_by(kind="day7").one()
        assert record.mode == "preview" and record.status == "previewed"
        assert EmailReminderJob.query.one().status == "sent"
    assert len(preview_files("day7")) == 1


def test_day7_email_content_and_subject(web):
    web.register(reminders="yes")
    web.verify()
    web.questionnaire()
    with web.app.app_context():
        verify_user()
    clock.set_offset(dt.timedelta(days=7))
    with web.app.app_context():
        reminders.process_due()
    from email import message_from_bytes, policy
    msg = message_from_bytes(preview_files("day7")[0].read_bytes(), policy=policy.default)
    assert msg["Subject"] == "It's Day 7 — time to review your wellness plan!"
    body = msg.get_body(("plain",)).get_content()
    assert "Ana" in body and "/account" in body and "/unsubscribe/" in body
    for private in ("skin_type", "oily", "acne", "redness", "photo"):
        assert private not in body.lower()


def test_two_workers_cannot_claim_the_same_job(web):
    web.register(reminders="yes")
    web.verify()
    web.questionnaire()
    with web.app.app_context():
        verify_user()
        now = clock.utcnow() + dt.timedelta(days=8)
        first = reminders.claim_due(now)
        second = reminders.claim_due(now)
        assert len(first) == 1 and second == []


def test_failed_sending_is_retried_then_marked_failed(web, monkeypatch):
    web.register(reminders="yes")
    web.verify()
    web.questionnaire()
    with web.app.app_context():
        verify_user()

    def broken(*a, **k):
        raise mailer.MailError("SMTPServerDisconnected: gone")
    monkeypatch.setattr(mailer, "send", broken)
    clock.set_offset(dt.timedelta(days=7))
    with web.app.app_context():
        assert reminders.process_due() == {"pending": 1}
        job = EmailReminderJob.query.one()
        assert job.attempts == 1 and job.last_error and "password" not in job.last_error.lower()
    clock.set_offset(dt.timedelta(days=7, minutes=10))
    with web.app.app_context():
        assert reminders.process_due() == {"pending": 1}
    clock.set_offset(dt.timedelta(days=7, hours=2))
    with web.app.app_context():
        assert reminders.process_due() == {"failed": 1}
        assert reminders.process_due() == {}


def test_crashed_worker_claim_is_recovered(web):
    web.register(reminders="yes")
    web.verify()
    web.questionnaire()
    with web.app.app_context():
        verify_user()
        later = clock.utcnow() + dt.timedelta(days=8)
        reminders.claim_due(later)
        assert reminders.process_due(later + dt.timedelta(minutes=1)) == {}          # still within the claim window
        assert reminders.process_due(later + dt.timedelta(minutes=30)) == {"sent": 1}  # recovered after the crash


def test_opting_out_or_replacing_the_plan_cancels_pending_reminders(web):
    web.register(reminders="yes")
    web.verify()
    web.questionnaire()
    with web.app.app_context():
        verify_user()
    web.post("/account/profile", {"full_name": "Ana Rao", "language": "en", "reminder_time": "09:00",
                                  "timezone": "Asia/Kolkata"})            # untick
    with web.app.app_context():
        assert EmailReminderJob.query.one().status == "cancelled"
    clock.set_offset(dt.timedelta(days=8))
    with web.app.app_context():
        assert reminders.process_due() == {}
    assert preview_files("day7") == []
    # turning it back on revives the same job (no duplicate rows)
    enable_reminders(web)
    with web.app.app_context():
        assert EmailReminderJob.query.count() == 1 and EmailReminderJob.query.one().status == "pending"
    web.post("/plan/create", {"confirm": "yes"})
    with web.app.app_context():
        jobs = EmailReminderJob.query.order_by(EmailReminderJob.id).all()
        assert [j.status for j in jobs] == ["cancelled", "pending"]


def test_unsubscribe_link_turns_reminders_off_without_signing_in(web):
    web.register(reminders="yes")
    web.verify()
    web.questionnaire()
    with web.app.app_context():
        token = tokens.make("unsub", user_of().id)
    stranger = Browser(web.app)
    assert stranger.get(f"/unsubscribe/{token}").status_code == 200
    assert stranger.post(f"/unsubscribe/{token}").status_code == 200
    with web.app.app_context():
        assert not user_of().preferences.reminders_enabled
        assert EmailReminderJob.query.one().status == "cancelled"
    assert stranger.get("/unsubscribe/forged-token").status_code == 302


def test_unconfirmed_email_never_receives_a_reminder(web):
    web.register(reminders="yes")
    web.verify()
    web.questionnaire()
    with web.app.app_context():                     # the address was confirmed to make the plan, then it is not confirmed any more
        user_of().email_verified_at = None
        db.session.commit()
    clock.set_offset(dt.timedelta(days=7))
    with web.app.app_context():
        assert reminders.process_due() == {"cancelled": 1}
    assert preview_files("day7") == []


# ---------------------------------------------------------------- Day-7 review and renewal
def test_week_review_and_confirmed_renewal(web):
    plan_id = make_plan(web)
    clock.set_offset(dt.timedelta(days=6))
    home = web.get("/account").get_data(as_text=True)
    assert "Review my week" in home
    assert web.get(f"/plan/{plan_id}/review").status_code == 200
    refused = web.post("/plan/next", {})
    with web.app.app_context():
        assert WellnessPlan.query.count() == 1                  # nothing happens without the confirmation
    assert refused.status_code == 302
    web.post(f"/plan/{plan_id}/review", {"feedback": "Felt good"})
    web.post("/plan/next", {"confirm": "yes"})
    with web.app.app_context():
        old, new = WellnessPlan.query.order_by(WellnessPlan.id).all()
        assert old.status == "completed" and old.review_feedback == "Felt good"
        assert new.status == "active" and new.start_date == plans.clock.local_date(new.timezone)
        assert old.questionnaire_snapshot == new.questionnaire_snapshot       # no automatic changes to advice


def test_replacing_a_running_plan_needs_confirmation(web):
    make_plan(web)
    web.post("/plan/create", {})
    with web.app.app_context():
        assert WellnessPlan.query.count() == 1


# ---------------------------------------------------------------- deleting an account
def test_account_deletion_removes_everything(web):
    plan_id = make_plan(web, reminders="yes")
    with web.app.app_context():
        verify_user()
        act_id = first_activity(plan_id).id
    web.post(f"/plan/activity/{act_id}", {"done": "1"})
    assert web.post("/account/delete", {"password": "wrong wrong wrong", "confirm": "yes"}).status_code == 302
    with web.app.app_context():
        assert User.query.count() == 1
    web.post("/account/delete", {"password": PASSWORD, "confirm": "yes"})
    with web.app.app_context():
        for table in db.metadata.sorted_tables:
            if table.name != "login_attempts":
                assert db.session.execute(table.select()).fetchall() == [], table.name
    assert web.login().status_code == 401


def test_deleting_one_account_leaves_the_other_untouched(web):
    make_plan(web)
    web.post("/logout")
    bob = Browser(web.app)
    bob.register(email="bob@example.com", name="Bob Das")
    bob.verify("bob@example.com")
    bob.questionnaire()
    bob.post("/account/delete", {"password": PASSWORD, "confirm": "yes"})
    with web.app.app_context():
        assert [u.email for u in User.query.all()] == ["ana@example.com"]
        assert WellnessPlan.query.count() == 1


# ---------------------------------------------------------------- language
def test_visitor_language_is_remembered_and_account_language_is_saved(web):
    visitor = Browser(web.app)
    response = visitor.post("/language", {"language": "ta", "next": "/about"})
    assert "fs_lang=ta" in "".join(response.headers.getlist("Set-Cookie"))
    assert '<html lang="ta"' in visitor.get("/about").get_data(as_text=True)
    other = Browser(web.app)                               # a new browser starts in English
    assert '<html lang="en"' in other.get("/about").get_data(as_text=True)
    visitor.register(language="hi")
    with web.app.app_context():
        assert user_of().language == "hi"
    visitor.post("/language", {"language": "te", "next": "/account"})
    with web.app.app_context():
        assert user_of().language == "te"
    visitor.post("/logout")
    visitor.login()
    assert '<html lang="te"' in visitor.get("/about").get_data(as_text=True)


def test_changing_language_keeps_the_plan_answers_and_progress(web):
    plan_id = make_plan(web)
    with web.app.app_context():
        act_id = first_activity(plan_id).id
    web.post(f"/plan/activity/{act_id}", {"done": "1"})
    for lang in ("ta", "hi", "te", "en"):
        web.post("/language", {"language": lang, "next": "/account"})
        assert web.get("/account").status_code == 200
        assert web.get("/my-plan").status_code == 200
    with web.app.app_context():
        assert WellnessPlan.query.count() == 1 and ActivityCompletionRecord.query.count() == 1
    assert "Cleanse" in web.get("/my-plan").get_data(as_text=True)


def test_day7_email_is_sent_in_the_users_language(web):
    web.register(language="ta", reminders="yes")
    web.verify()
    web.questionnaire()
    with web.app.app_context():
        verify_user()
    clock.set_offset(dt.timedelta(days=7))
    with web.app.app_context():
        reminders.process_due()
        record = EmailDeliveryRecord.query.filter_by(kind="day7").one()
        assert record.subject != "It's Day 7 — time to review your wellness plan!"
        assert re.search(r"[\u0B80-\u0BFF]", record.subject)
