"""Read-only look at the reminder queue. Changes nothing, sends nothing, prints no address or secret.

    python -X utf8 scripts/reminder_status.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import app  # noqa: E402
from models import EmailReminderJob, User, WellnessPlan  # noqa: E402
from modules import clock, mailer  # noqa: E402


def main():
    with app.app_context():
        print("mail mode:", mailer.mode(), "| SMTP configured:", mailer.smtp_ready())
        counts = {}
        for job in EmailReminderJob.query.all():
            counts[job.status] = counts.get(job.status, 0) + 1
        print("jobs by status:", counts or "none")
        print("users:", User.query.count(), "| plans:", WellnessPlan.query.count(), "| now (UTC):", clock.utcnow())
        for job in EmailReminderJob.query.filter_by(status="pending").order_by(EmailReminderJob.run_at):
            print(f" pending job {job.id}: due {job.run_at} UTC, attempts {job.attempts}")


if __name__ == "__main__":
    main()
