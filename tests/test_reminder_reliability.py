"""Extra reminder reliability, per-language e-mail and mail-safety checks (simulated clock, preview mode only)."""
import datetime as dt
import logging
import re

import pytest

import config
from extensions import db
from models import EmailDeliveryRecord, EmailReminderJob, WellnessPlan
from modules import clock, mailer, reminders
from tests.test_accounts import Browser, enable_reminders, preview_files, user_of, verify_user  # noqa: F401
from tests.test_accounts import web  # noqa: F401  (fixture)

SCRIPT = {"ta": r"[\u0B80-\u0BFF]", "hi": r"[\u0900-\u097F]", "te": r"[\u0C00-\u0C7F]"}


def _ready(web, **extra):
    web.register(reminders="yes", **extra)
    web.verify()
    web.questionnaire()
    with web.app.app_context():
        verify_user()


def test_changing_timezone_moves_the_pending_reminder(web):
    _ready(web)
    with web.app.app_context():
        plan = WellnessPlan.query.one()
        assert EmailReminderJob.query.one().run_at == dt.datetime.combine(plan.end_date, dt.time(3, 30))
    web.post("/account/profile", {"full_name": "Ana Rao", "language": "en", "reminders": "yes",
                                  "reminder_time": "09:00", "timezone": "Europe/London"})
    with web.app.app_context():
        job = EmailReminderJob.query.one()
        plan = WellnessPlan.query.one()
        london = dt.datetime.combine(plan.end_date, dt.time(9, 0))
        assert abs((job.run_at - london).total_seconds()) <= 3600        # 09:00 in London is 08:00 or 09:00 UTC
        assert EmailReminderJob.query.count() == 1


def test_changing_the_reminder_time_moves_the_pending_reminder(web):
    _ready(web)
    web.post("/account/profile", {"full_name": "Ana Rao", "language": "en", "reminders": "yes",
                                  "reminder_time": "18:30", "timezone": "Asia/Kolkata"})
    with web.app.app_context():
        plan = WellnessPlan.query.one()
        assert EmailReminderJob.query.one().run_at == dt.datetime.combine(plan.end_date, dt.time(13, 0))


def test_no_email_one_minute_before_and_one_after_the_due_time(web):
    _ready(web)
    with web.app.app_context():
        due = EmailReminderJob.query.one().run_at
    clock.set_offset(dt.timedelta(0))
    real_now = clock.utcnow()
    clock.set_offset(due - real_now - dt.timedelta(minutes=1))
    with web.app.app_context():
        assert reminders.process_due() == {}
    clock.set_offset(due - real_now + dt.timedelta(minutes=1))
    with web.app.app_context():
        assert reminders.process_due() == {"sent": 1}


def test_a_worker_that_was_off_sends_the_missed_reminder_when_it_starts_again(web):
    _ready(web)
    clock.set_offset(dt.timedelta(days=12))                     # the computer was off for days
    with web.app.app_context():
        assert reminders.process_due() == {"sent": 1}
        assert reminders.process_due() == {}                    # and only once


def test_worker_main_sends_without_any_browser_session(web, monkeypatch):
    """The worker needs only the database: no request, session or signed-in browser."""
    import sys
    import worker
    _ready(web)
    clock.set_offset(dt.timedelta(days=7))
    web.post("/logout")
    monkeypatch.setattr(worker, "app", web.app)
    monkeypatch.setattr(sys, "argv", ["worker.py", "--once"])
    worker.main()
    with web.app.app_context():
        assert EmailReminderJob.query.one().status == "sent"
    assert len(preview_files("day7")) == 1


@pytest.mark.parametrize("lang", ["ta", "hi", "te"])
def test_reminder_verification_and_reset_emails_follow_the_profile_language(web, lang):
    web.register(language=lang, reminders="yes")
    web.verify()
    web.questionnaire()
    with web.app.app_context():
        subjects = [r.subject for r in EmailDeliveryRecord.query.filter_by(kind="verify")]
        assert subjects and all(re.search(SCRIPT[lang], s) for s in subjects)
        verify_user()
    web.post("/logout")
    web.post("/forgot", {"email": "ana@example.com"})
    clock.set_offset(dt.timedelta(days=7))
    with web.app.app_context():
        reminders.process_due()
        for kind in ("reset", "day7"):
            record = EmailDeliveryRecord.query.filter_by(kind=kind).first()
            assert record is not None and re.search(SCRIPT[lang], record.subject), kind
    from email import message_from_bytes, policy
    for path in preview_files("day7") + preview_files("reset"):
        msg = message_from_bytes(path.read_bytes(), policy=policy.default)
        assert re.search(SCRIPT[lang], msg.get_body(("plain",)).get_content())


def test_day7_email_has_no_plan_details_or_health_data(web):
    _ready(web, )
    clock.set_offset(dt.timedelta(days=7))
    with web.app.app_context():
        reminders.process_due()
    from email import message_from_bytes, policy
    msg = message_from_bytes(preview_files("day7")[0].read_bytes(), policy=policy.default)
    text = (msg.get_body(("plain",)).get_content() + msg.get_body(("html",)).get_content()).lower()
    for word in ("acne", "skin type", "bmi", "allerg", "password"):
        assert word not in text


def test_smtp_secrets_are_not_logged_or_recorded(web, monkeypatch, caplog):
    secret = "app-password-should-never-appear"
    monkeypatch.setattr(config, "MAIL_MODE", "smtp")
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.example.invalid")
    monkeypatch.setattr(config, "SMTP_USERNAME", "sender@example.invalid")
    monkeypatch.setattr(config, "SMTP_PASSWORD", secret)
    monkeypatch.setattr(config, "MAIL_FROM", "FaceSkin AI <sender@example.invalid>")

    class Boom:
        def __init__(self, *a, **k):
            raise OSError("connection refused")
    monkeypatch.setattr(mailer.smtplib, "SMTP", Boom)
    caplog.set_level(logging.DEBUG)
    web.register()
    with web.app.app_context():
        record = EmailDeliveryRecord.query.filter_by(kind="verify").first()
        assert record is not None and record.status != "sent"
        assert secret not in (record.error or "")
    assert secret not in caplog.text


def test_preview_is_the_default_and_smtp_needs_a_host(monkeypatch):
    monkeypatch.setattr(config, "MAIL_MODE", "smtp")
    monkeypatch.setattr(config, "SMTP_HOST", "")
    assert mailer.mode() == "preview"
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(config, "MAIL_FROM", "FaceSkin AI <sender@example.invalid>")
    assert mailer.mode() == "smtp"
    monkeypatch.setattr(config, "MAIL_MODE", "preview")
    assert mailer.mode() == "preview"


def test_env_files_and_secrets_are_not_tracked():
    import pathlib
    import subprocess
    root = pathlib.Path(__file__).resolve().parents[1]
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True).stdout.split()
    assert ".env" not in tracked
    assert not [f for f in tracked if f.endswith((".db", ".sqlite", ".sqlite3"))]
    example = (root / ".env.example").read_text(encoding="utf-8")
    assert re.search(r"^SMTP_PASSWORD=$", example, re.M) and re.search(r"^SMTP_USERNAME=$", example, re.M)


def test_send_test_email_command_refuses_without_confirm_or_smtp(web):
    runner = web.app.test_cli_runner()
    out = runner.invoke(args=["send-test-email", "--to", "someone@example.invalid"]).output
    assert "Nothing sent" in out
    result = runner.invoke(args=["send-test-email", "--to", "someone@example.invalid", "--confirm"])
    assert result.exit_code == 1 and "Not sent" in result.output       # preview mode: refuses
    assert "SMTP_PASSWORD" not in runner.invoke(args=["email-status"]).output.replace("SMTP_PASSWORD set", "")
