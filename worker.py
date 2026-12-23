"""Reminder worker. Keep this running (separately from the website) so Day-7 e-mails go out on time.

    python worker.py            runs forever, checking every 60 seconds
    python worker.py --once     one check, then exit (for Windows Task Scheduler or cron)

It needs the same .env as the website. With MAIL_MODE=preview (the default) it only writes preview files.
If this program is not running, or the computer is switched off, no e-mail is sent; due reminders are sent
as soon as the worker starts again.
"""
import argparse
import logging
import time

from app import app
from modules import mailer, reminders

log = logging.getLogger("faceskin.worker")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--once", action="store_true", help="check once and exit")
    parser.add_argument("--interval", type=int, default=60, help="seconds between checks")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    log.info("Reminder worker started. Mail mode: %s", mailer.mode())
    while True:
        with app.app_context():
            try:
                counts = reminders.process_due()
                if counts:
                    log.info("Processed reminders: %s", counts)
            except Exception:
                log.exception("Reminder check failed; will try again")
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
