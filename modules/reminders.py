"""Day-7 e-mail reminders stored in the database and sent by a separate worker (worker.py).

Nothing here uses a browser timer, so a reminder can go out while the user is logged out. It does need the worker
(or the Flask command `flask send-reminders`) to be running at the time. A job is claimed with one atomic UPDATE,
so two workers can never send the same reminder.
"""
import datetime as dt
import logging

from sqlalchemy import update

import config
from extensions import db
from models import EmailReminderJob, User, WellnessPlan
from modules import clock

log = logging.getLogger("faceskin.reminders")
MAX_ATTEMPTS = 3
RETRY_MINUTES = (5, 30)             # wait before the 2nd and 3rd attempt
STALE_CLAIM_MINUTES = 10            # a claimed job older than this was abandoned by a crashed worker


def run_at_for(plan, hhmm: str, timezone: str = None) -> dt.datetime:
    """UTC time of hh:mm on the plan's last day, in the user's current timezone (the plan's own if none given)."""
    hour, minute = (int(x) for x in hhmm.split(":"))
    local = dt.datetime.combine(plan.end_date, dt.time(hour, minute))
    return clock.to_utc_naive(local, timezone if clock.valid_timezone(timezone or "") else plan.timezone)


def schedule_day7(plan) -> "EmailReminderJob | None":
    """Create (or revive) the Day-7 job for this plan, but only if the user consented."""
    user = db.session.get(User, plan.user_id)
    prefs = user.preferences
    if prefs is None or not prefs.reminders_enabled:
        return None
    job = EmailReminderJob.query.filter_by(plan_id=plan.id, kind="day7").first()
    when = run_at_for(plan, prefs.reminder_time, prefs.timezone)
    if job is None:
        job = EmailReminderJob(user_id=user.id, plan_id=plan.id, kind="day7", run_at=when)
        db.session.add(job)
    elif job.status in ("pending", "cancelled"):
        job.status, job.run_at, job.attempts, job.last_error = "pending", when, 0, None
    return job


def cancel_for_plan(plan_id: int) -> int:
    n = (EmailReminderJob.query.filter(EmailReminderJob.plan_id == plan_id,
                                       EmailReminderJob.status.in_(("pending", "claimed")))
         .update({"status": "cancelled"}, synchronize_session=False))
    return n


def cancel_for_user(user_id: int) -> int:
    return (EmailReminderJob.query.filter(EmailReminderJob.user_id == user_id,
                                          EmailReminderJob.status.in_(("pending", "claimed")))
            .update({"status": "cancelled"}, synchronize_session=False))


def sync_user(user) -> None:
    """Call after notification settings change: schedule, move or cancel the active plan's job."""
    plan = WellnessPlan.query.filter_by(user_id=user.id, status="active").order_by(WellnessPlan.id.desc()).first()
    if plan is None:
        return
    if user.preferences and user.preferences.reminders_enabled:
        schedule_day7(plan)
    else:
        cancel_for_plan(plan.id)


def recover_stale(now: dt.datetime) -> int:
    """Put jobs abandoned by a crashed worker back in the queue (restart recovery)."""
    limit = now - dt.timedelta(minutes=STALE_CLAIM_MINUTES)
    n = (EmailReminderJob.query.filter(EmailReminderJob.status == "claimed", EmailReminderJob.claimed_at < limit)
         .update({"status": "pending"}, synchronize_session=False))
    db.session.commit()
    return n


def claim_due(now: dt.datetime, limit: int = 20) -> list:
    """Atomically claim due jobs. Only the process whose UPDATE changes the row gets the job."""
    ids = [j.id for j in EmailReminderJob.query.filter(EmailReminderJob.status == "pending",
                                                       EmailReminderJob.run_at <= now)
           .order_by(EmailReminderJob.run_at).limit(limit)]
    claimed = []
    for job_id in ids:
        result = db.session.execute(
            update(EmailReminderJob)
            .where(EmailReminderJob.id == job_id, EmailReminderJob.status == "pending")
            .values(status="claimed", claimed_at=now, attempts=EmailReminderJob.attempts + 1))
        db.session.commit()
        if result.rowcount == 1:
            claimed.append(job_id)
    return claimed


def _unsubscribe_link(user) -> str:
    from modules.tokens import make
    return f"{config.APP_BASE_URL}/unsubscribe/{make('unsub', user.id)}"


def deliver(job_id: int) -> str:
    """Send one claimed job. Returns the final status: sent | cancelled | pending (will retry) | failed."""
    from modules import mailer
    job = db.session.get(EmailReminderJob, job_id)
    user = db.session.get(User, job.user_id)
    plan = db.session.get(WellnessPlan, job.plan_id)
    prefs = user.preferences if user else None
    if not (user and plan and plan.status == "active" and prefs and prefs.reminders_enabled and user.verified):
        job.status = "cancelled"                      # consent withdrawn, plan replaced, or e-mail never confirmed
        db.session.commit()
        return "cancelled"
    try:
        mailer.send("day7", user.email, user.id, user.language, job_id=job.id, name=user.first_name,
                    link=f"{config.APP_BASE_URL}/account", unsubscribe=_unsubscribe_link(user))
    except mailer.MailError as error:
        job.last_error = str(error)[:300]
        if job.attempts >= MAX_ATTEMPTS:
            job.status = "failed"
        else:
            job.status = "pending"
            job.run_at = clock.utcnow() + dt.timedelta(minutes=RETRY_MINUTES[min(job.attempts - 1, 1)])
        db.session.commit()
        return job.status
    job.status, job.last_error = "sent", None
    db.session.commit()
    return "sent"


def process_due(now: dt.datetime = None) -> dict:
    """One pass of the worker: recover abandoned jobs, claim what is due, deliver it."""
    now = now or clock.utcnow()
    recover_stale(now)
    counts = {}
    for job_id in claim_due(now):
        outcome = deliver(job_id)
        counts[outcome] = counts.get(outcome, 0) + 1
    return counts
