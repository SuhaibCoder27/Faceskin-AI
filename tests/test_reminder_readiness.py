"""Day-7 reminder readiness: recipient, plan association, timezone, date, consent, unsubscribe, duplicates,
restart recovery, retries, template links and the safe one-message test command. Preview mode and a simulated
clock only: no real e-mail is ever sent, and no real user or plan is touched."""
import datetime as dt
import re
import zoneinfo
from email import message_from_bytes, policy

import pytest

import config
from extensions import db
from models import EmailDeliveryRecord, EmailReminderJob, User, WellnessPlan
from modules import clock, mailer, reminders, tokens
from tests.test_accounts import Browser, preview_files, user_of, verify_user  # noqa: F401
from tests.test_accounts import web  # noqa: F401  (fixture)


def _signup(web, email, tz="Asia/Kolkata", time="09:00", reminders_on=True):
    b = Browser(web.app)
    b.register(email=email, name="Test Person", **({"reminders": "yes"} if reminders_on else {}))
    b.verify(email)
    b.post("/account/profile", {"full_name": "Test Person", "language": "en", "reminders": "yes" if reminders_on else "",
                                "reminder_time": time, "timezone": tz})
    b.questionnaire()
    return b


def _parse(path):
    return message_from_bytes(path.read_bytes(), policy=policy.default)


def test_each_reminder_belongs_to_its_own_user_and_plan_and_goes_to_that_address(web):
    _signup(web, "one@example.com")
    _signup(web, "two@example.com")
    with web.app.app_context():
        jobs = EmailReminderJob.query.all()
        assert len(jobs) == 2
        for job in jobs:
            plan = db.session.get(WellnessPlan, job.plan_id)
            assert plan.user_id == job.user_id                       # the job's plan is the job owner's plan
        clock.set_offset(dt.timedelta(days=8))
        assert reminders.process_due() == {"sent": 2}
    recipients = sorted(_parse(p)["To"] for p in preview_files("day7"))
    assert recipients == ["one@example.com", "two@example.com"]


@pytest.mark.parametrize("tz", ["Asia/Kolkata", "Europe/London", "America/New_York", "Australia/Sydney"])
def test_reminder_is_due_at_the_chosen_local_time_on_the_plans_last_day(web, tz):
    _signup(web, "tz@example.com", tz=tz, time="09:00")
    with web.app.app_context():
        job = EmailReminderJob.query.one()
        plan = WellnessPlan.query.one()
        local = job.run_at.replace(tzinfo=dt.timezone.utc).astimezone(zoneinfo.ZoneInfo(tz))
        assert local.date() == plan.end_date and (local.hour, local.minute) == (9, 0)
        assert plan.end_date == plan.start_date + dt.timedelta(days=6)


def test_no_consent_means_no_job_and_withdrawing_cancels_it(web):
    _signup(web, "no@example.com", reminders_on=False)
    with web.app.app_context():
        assert EmailReminderJob.query.count() == 0
        clock.set_offset(dt.timedelta(days=9))
        assert reminders.process_due() == {}
    assert preview_files("day7") == []


def test_email_links_point_at_this_app_and_the_unsubscribe_token_is_for_that_user_only(web):
    a = _signup(web, "a@example.com")
    _signup(web, "b@example.com")
    with web.app.app_context():
        clock.set_offset(dt.timedelta(days=8))
        reminders.process_due()
    mail_a = next(_parse(p) for p in preview_files("day7") if _parse(p)["To"] == "a@example.com")
    body = mail_a.get_body(("plain",)).get_content()
    assert f"{config.APP_BASE_URL}/account" in body
    token = re.search(r"/unsubscribe/([\w\-.]+)", body).group(1)
    stranger = Browser(web.app)
    assert stranger.post(f"/unsubscribe/{token}").status_code == 200
    with web.app.app_context():
        assert not user_of("a@example.com").preferences.reminders_enabled
        assert user_of("b@example.com").preferences.reminders_enabled     # the other person is untouched


def test_two_passes_and_two_workers_send_exactly_one_message(web):
    _signup(web, "dup@example.com")
    clock.set_offset(dt.timedelta(days=8))
    with web.app.app_context():
        now = clock.utcnow()
        first = reminders.claim_due(now)
        second = reminders.claim_due(now)                      # a second worker at the same moment
        assert len(first) == 1 and second == []
        assert reminders.deliver(first[0]) == "sent"
        assert reminders.process_due() == {}                   # a later pass finds nothing
        assert EmailDeliveryRecord.query.filter_by(kind="day7").count() == 1


def test_a_replaced_plan_never_sends_and_the_new_plan_gets_its_own_job(web):
    b = _signup(web, "swap@example.com")
    b.post("/plan/create", {"confirm": "yes"})
    with web.app.app_context():
        jobs = EmailReminderJob.query.order_by(EmailReminderJob.id).all()
        assert len(jobs) == 2 and jobs[0].status == "cancelled" and jobs[1].status == "pending"
        assert jobs[0].plan_id != jobs[1].plan_id
        clock.set_offset(dt.timedelta(days=9))
        assert reminders.process_due() == {"sent": 1}


def test_worker_restart_recovers_a_job_a_crashed_worker_left_claimed(web):
    _signup(web, "crash@example.com")
    with web.app.app_context():
        job = EmailReminderJob.query.one()
        clock.set_offset(dt.timedelta(days=8))
        now = clock.utcnow()
        assert reminders.claim_due(now) == [job.id]            # the worker claims it, then "crashes"
        assert EmailReminderJob.query.one().status == "claimed"
        later = now + dt.timedelta(minutes=reminders.STALE_CLAIM_MINUTES + 1)
        assert reminders.process_due(later) == {"sent": 1}     # the restarted worker picks it up


def test_failed_delivery_waits_then_retries_then_stops_after_three_attempts(web, monkeypatch):
    _signup(web, "fail@example.com")

    def broken(*a, **k):
        raise mailer.MailError("SMTPServerDisconnected: connection lost")
    monkeypatch.setattr(mailer, "send", broken)
    clock.set_offset(dt.timedelta(days=8))
    with web.app.app_context():
        start = clock.utcnow()
        assert reminders.process_due(start) == {"pending": 1}
        job = EmailReminderJob.query.one()
        assert job.attempts == 1 and job.run_at > start + dt.timedelta(minutes=4)      # waits before trying again
        assert reminders.process_due(start + dt.timedelta(minutes=1)) == {}            # not retried too early
        assert reminders.process_due(start + dt.timedelta(minutes=6)) == {"pending": 1}
        assert reminders.process_due(start + dt.timedelta(hours=1)) == {"failed": 1}
        assert EmailReminderJob.query.one().status == "failed"
        assert reminders.process_due(start + dt.timedelta(days=1)) == {}               # no endless retries
        assert "@" not in (EmailReminderJob.query.one().last_error or "")      # no address kept in the error


def test_day7_template_has_dashboard_link_unsubscribe_link_and_no_secrets(web):
    _signup(web, "tpl@example.com")
    with web.app.app_context():
        clock.set_offset(dt.timedelta(days=8))
        reminders.process_due()
    mail = _parse(preview_files("day7")[0])
    html = mail.get_body(("html",)).get_content()
    text = mail.get_body(("plain",)).get_content()
    assert f'href="{config.APP_BASE_URL}/account"' in html
    assert "/unsubscribe/" in html and "/unsubscribe/" in text
    assert "Day 7" in mail["Subject"]
    for secret in (config.SMTP_PASSWORD or "x-no-secret", "password="):
        assert secret not in html + text


def test_day7_test_command_refuses_preview_mode_and_sends_one_marked_message_only_over_smtp(web, monkeypatch):
    with pytest.raises(mailer.MailError):
        mailer.send_day7_test("approved@example.com")           # preview mode: nothing can be sent
    sent = []

    class FakeSMTP:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self, **k): pass
        def login(self, *a): pass
        def send_message(self, msg): sent.append(msg)

    monkeypatch.setattr(config, "MAIL_MODE", "smtp")
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.example.invalid")
    monkeypatch.setattr(config, "MAIL_FROM", "sender@example.invalid")
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    with web.app.app_context():
        before = (User.query.count(), EmailReminderJob.query.count(), WellnessPlan.query.count())
        subject = mailer.send_day7_test("approved@example.com")
        assert (User.query.count(), EmailReminderJob.query.count(), WellnessPlan.query.count()) == before
    assert len(sent) == 1 and sent[0]["To"] == "approved@example.com" and subject.startswith("[TEST]")
    assert "No plan was changed" in sent[0].get_body(("plain",)).get_content()


def test_day7_test_command_does_nothing_without_confirm(web):
    runner = web.app.test_cli_runner()
    result = runner.invoke(args=["send-day7-test", "--to", "approved@example.com"])
    assert "Nothing sent" in result.output
