"""Regression tests for the registration / verification / reset / reminder e-mail workflows (offline)."""
import datetime as dt
import logging
import os
import re
import smtplib
from email import message_from_bytes, policy

import pytest

import config
from extensions import db
from models import EmailDeliveryRecord, EmailReminderJob, User
from modules import clock, mailer, reminders
from tests.test_accounts import Browser, PASSWORD, link_in, preview_files, user_of, verify_user  # noqa: F401
from tests.test_accounts import web  # noqa: F401


def _records(kind=None):
    q = EmailDeliveryRecord.query
    return q.filter_by(kind=kind).all() if kind else q.all()


# ---- the bug: the preview file could not be written (Windows 260-character path limit) -> HTTP 500
def test_preview_works_when_the_folder_path_is_longer_than_windows_allows(web, monkeypatch, tmp_path):
    deep = tmp_path
    for _ in range(12):
        deep = deep / ("long-folder-name-" + "x" * 20)
    monkeypatch.setattr(config, "MAIL_PREVIEW_DIR", deep / "mail_preview")
    assert len(str(config.MAIL_PREVIEW_DIR)) > 260 or os.name != "nt"
    r = web.register()
    assert r.status_code == 302                                    # was 500 on Windows
    with web.app.app_context():
        assert [x.status for x in _records("verify")] == ["previewed"]
    assert list(mailer._long(config.MAIL_PREVIEW_DIR).glob("*_verify_*.eml"))


def test_preview_filename_is_short_and_contains_no_address(web):
    web.register()
    name = preview_files("verify")[0].name
    assert len(name) < 40 and "ana" not in name and "example" not in name


def test_unwritable_preview_folder_is_reported_not_a_500(web, monkeypatch):
    def boom(*a, **k):
        raise PermissionError("denied")
    monkeypatch.setattr(mailer.Path, "write_bytes", boom)
    r = web.register()
    assert r.status_code == 302                                    # the account exists and the page still loads
    page = web.get("/verify-pending").get_data(as_text=True)       # the sign-in screen for unconfirmed accounts
    assert "could not be sent" in page or "confirm" in page.lower()
    with web.app.app_context():
        assert User.query.count() == 1
        rec = _records("verify")
        assert len(rec) == 1 and rec[0].status == "failed" and "PermissionError" in rec[0].error
    monkeypatch.undo()
    assert web.post("/verify/resend", follow=True).status_code == 200      # the user can recover without registering again
    with web.app.app_context():
        assert User.query.count() == 1 and [r.status for r in _records("verify")][-1] == "previewed"


def test_resend_verification_and_link_verifies_the_right_user(web):
    web.register()
    web.post("/verify/resend")
    files = preview_files("verify")
    assert len(files) == 2
    link = link_in(files[-1])
    r = web.c.get(link, follow_redirects=True)
    assert r.status_code == 200
    with web.app.app_context():
        assert user_of().email_verified_at is not None


def test_account_is_never_marked_verified_by_a_failed_email(web, monkeypatch):
    monkeypatch.setattr(config, "MAIL_MODE", "smtp")
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.example.invalid")
    monkeypatch.setattr(config, "MAIL_FROM", "FaceSkin AI <a@example.invalid>")
    monkeypatch.setattr(mailer.smtplib, "SMTP", lambda *a, **k: (_ for _ in ()).throw(OSError("no route")))
    assert web.register().status_code == 302
    with web.app.app_context():
        assert user_of().email_verified_at is None


@pytest.mark.parametrize("error", [smtplib.SMTPAuthenticationError(535, b"bad credentials"),
                                   smtplib.SMTPRecipientsRefused({"a@b.c": (550, b"no")}),
                                   TimeoutError("timed out"), ConnectionRefusedError("refused")])
def test_smtp_failures_show_a_message_and_keep_one_account(web, monkeypatch, error):
    monkeypatch.setattr(config, "MAIL_MODE", "smtp")
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.example.invalid")
    monkeypatch.setattr(config, "MAIL_FROM", "FaceSkin AI <a@example.invalid>")

    class Down:
        def __init__(self, *a, **k):
            raise error
    monkeypatch.setattr(mailer.smtplib, "SMTP", Down)
    assert web.register().status_code == 302
    assert web.post("/verify/resend", follow=True).status_code == 200
    with web.app.app_context():
        assert User.query.count() == 1
        assert {r.status for r in _records("verify")} == {"failed"}
    web.post("/logout")
    assert web.register().status_code == 400                       # signing up again with the same address is refused


def test_template_error_is_handled_as_a_failed_email(web, monkeypatch):
    monkeypatch.setattr(mailer, "render", lambda *a, **k: (_ for _ in ()).throw(KeyError("template")))
    assert web.register().status_code == 302
    with web.app.app_context():
        assert [r.status for r in _records("verify")] == ["failed"]


def test_smtp_mode_sends_one_message_with_html_and_plain_parts(web, monkeypatch):
    sent = []

    class Fake:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self, **k): pass
        def login(self, *a): pass
        def send_message(self, m): sent.append(m)
    monkeypatch.setattr(config, "MAIL_MODE", "smtp")
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.example.invalid")
    monkeypatch.setattr(config, "SMTP_USERNAME", "a@example.invalid")
    monkeypatch.setattr(config, "SMTP_PASSWORD", "unit-test-secret")
    monkeypatch.setattr(config, "MAIL_FROM", "FaceSkin AI <a@example.invalid>")
    monkeypatch.setattr(mailer.smtplib, "SMTP", Fake)
    web.register()
    assert len(sent) == 1
    msg = sent[0]
    assert msg.get_body(("plain",)) is not None and msg.get_body(("html",)) is not None
    with web.app.app_context():
        assert [r.status for r in _records("verify")] == ["sent"]


# ---- password reset
def test_password_reset_full_flow_and_login_with_new_password(web):
    web.register()
    with web.app.app_context():
        verify_user()
    web.post("/logout")
    web.post("/forgot", {"email": "ana@example.com"})
    link = link_in(preview_files("reset")[0])
    token = link.rsplit("/", 1)[1]
    assert web.get(f"/reset/{token}").status_code == 200
    new = "a brand new passphrase"
    assert web.post(f"/reset/{token}", {"password": new, "confirm": new}).status_code in (200, 302)
    web.post("/logout")
    assert web.login(password=new).status_code == 302
    web.post("/logout")
    web.post(f"/reset/{token}", {"password": PASSWORD + "z", "confirm": PASSWORD + "z"})          # a second use is refused
    assert web.login(password=PASSWORD + "z").status_code == 401
    assert web.login(password=new).status_code == 302


def test_reset_with_invalid_or_expired_token_is_refused(web, monkeypatch):
    web.register()
    assert web.get("/reset/not-a-real-token").status_code in (302, 400, 404)
    web.post("/logout")
    web.post("/forgot", {"email": "ana@example.com"})
    token = link_in(preview_files("reset")[0]).rsplit("/", 1)[1]
    monkeypatch.setattr(config, "RESET_TOKEN_MINUTES", -1)           # token age is wall-clock time, so shrink the limit
    new = "another long passphrase"
    web.post(f"/reset/{token}", {"password": new, "confirm": new})
    assert web.login(password=new).status_code == 401              # the expired link changed nothing
    assert web.login().status_code == 302                          # the original password still works


def test_forgot_password_for_an_unknown_address_is_generic_and_sends_nothing(web):
    a = web.post("/forgot", {"email": "nobody@example.com"})
    assert a.status_code in (200, 302)
    assert preview_files("reset") == []


def test_reset_email_failure_does_not_reveal_whether_the_account_exists(web, monkeypatch):
    web.register()
    web.post("/logout")
    monkeypatch.setattr(mailer.Path, "write_bytes", lambda *a, **k: (_ for _ in ()).throw(OSError("disk")))
    known = web.post("/forgot", {"email": "ana@example.com"})
    unknown = web.post("/forgot", {"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code
    assert known.get_data(as_text=True) == unknown.get_data(as_text=True) or known.headers.get("Location") == unknown.headers.get("Location")


# ---- design and languages
@pytest.mark.parametrize("lang,script", [("en", r"[A-Za-z]"), ("ta", r"[\u0B80-\u0BFF]"), ("hi", r"[\u0900-\u097F]"), ("te", r"[\u0C00-\u0C7F]")])
@pytest.mark.parametrize("kind", ["verify", "reset", "day7"])
def test_emails_are_branded_responsive_and_translated(web, lang, script, kind):
    with web.app.app_context():
        subject, text, html = mailer.render(kind, lang, name="Ana", link="http://127.0.0.1:5000/x/y",
                                            unsubscribe="http://127.0.0.1:5000/unsubscribe/t")
    assert "FaceSkin AI" in html and "#4f7560" in html and "#f8f6f1" in html
    assert 'name="viewport"' in html and "max-width:560px" in html
    assert 'href="http://127.0.0.1:5000/x/y"' in html                # the action button
    assert "http://127.0.0.1:5000/x/y" in text                      # plain-text fallback keeps the link
    assert re.search(script, subject) and re.search(script, text)
    if lang != "en":
        assert not re.search(r"Confirm your|Reset your|time to review", subject)


def test_email_html_escapes_user_supplied_names(web):
    with web.app.app_context():
        _, _, html = mailer.render("verify", "en", name='<script>alert(1)</script>', link="http://127.0.0.1:5000/v/t")
    assert "<script>" not in html


# ---- logging must not be silenced by the migration step (that hid this bug's traceback)
def test_application_logging_is_not_disabled():
    import app  # noqa: F401
    assert logging.getLogger("faceskin").disabled is False
    assert logging.getLogger("faceskin.mail").disabled is False


# ---- Day-7 reminder end to end with the new mailer
def test_day7_reminder_survives_a_failed_attempt_then_sends_once(web, monkeypatch):
    web.register(reminders="yes")
    web.verify()
    web.questionnaire()
    clock.set_offset(dt.timedelta(days=7))
    real = mailer.Path.write_bytes
    monkeypatch.setattr(mailer.Path, "write_bytes", lambda *a, **k: (_ for _ in ()).throw(OSError("disk")))
    with web.app.app_context():
        reminders.process_due()
        job = EmailReminderJob.query.one()
        assert job.status == "pending" and job.attempts == 1
    monkeypatch.setattr(mailer.Path, "write_bytes", real)
    clock.set_offset(dt.timedelta(days=7, minutes=10))
    with web.app.app_context():
        assert reminders.process_due() == {"sent": 1}
        assert reminders.process_due() == {}
    msg = message_from_bytes(preview_files("day7")[0].read_bytes(), policy=policy.default)
    assert "/account" in msg.get_body(("plain",)).get_content()
    assert len(preview_files("day7")) == 1


def test_two_accounts_keep_separate_verification_state(web):
    web.register()
    bob = Browser(web.app)
    bob.register(email="bob@example.com", name="Bob Das")
    link = link_in(sorted(preview_files("verify"))[0])
    web.c.get(link)
    with web.app.app_context():
        assert user_of("ana@example.com").email_verified_at is not None or user_of("bob@example.com").email_verified_at is not None
        assert not (user_of("ana@example.com").email_verified_at and user_of("bob@example.com").email_verified_at)


def test_day7_html_keeps_the_unsubscribe_link(web):
    with web.app.app_context():
        _, text, html = mailer.render("day7", "ta", name="Ana", link="http://127.0.0.1:5000/account",
                                      unsubscribe="http://127.0.0.1:5000/unsubscribe/tok")
    assert 'href="http://127.0.0.1:5000/unsubscribe/tok"' in html and "/unsubscribe/tok" in text
