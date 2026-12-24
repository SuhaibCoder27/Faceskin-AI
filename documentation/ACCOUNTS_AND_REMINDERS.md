# Accounts, 7-day plans and Day-7 reminders

## What was added

- Register, sign in/out, e-mail verification, forgot/reset password, remember me, change password, edit profile,
  delete account.
- A personal dashboard with a saved 7-day wellness plan (Day 1 = the day the plan is created in the user's time zone,
  Day 7 = start + 6). The plan is stored in the database and is **not** regenerated on login.
- Daily tick-boxes saved per user (a habit tracker, not a medical score), plan history, weekly review and renewal
  (the user confirms; advice never changes automatically).
- A Day-7 e-mail reminder (only with consent, default 09:00 in the user's time zone, default zone Asia/Kolkata).
  Subject: **It's Day 7 — time to review your wellness plan!**

## Security summary

Werkzeug password hashing; CSRF token on every POST; signed, expiring, single-purpose tokens (verify 24 h, reset 60 min,
reset link works once); database-backed login rate limiting (5 failures / 15 min); generic login errors and equalised
timing; safe `next` redirects; server-side validation; HttpOnly + SameSite cookies, `Secure` cookies when
`FACESKIN_COOKIE_SECURE=1`; every plan/activity query is filtered by the signed-in user and answers 404 otherwise;
**face photographs are never stored** (only the questionnaire answers and the text summary); deleting the account removes
all of that person's rows; `instance/` (database, secret key, mail preview) is git-ignored.

## Configuration (environment variables, see `.env.example`)

| Variable | Meaning |
|---|---|
| `FACESKIN_SECRET_KEY` | Session signing key. If unset a random key is created once in `instance/secret_key`. Set it in production. |
| `FACESKIN_DATABASE_URL` | Default SQLite `instance/faceskin_users.db`; a `postgresql://...` URL also works. |
| `FACESKIN_COOKIE_SECURE` | `1` when served over HTTPS. |
| `MAIL_MODE` | `preview` (default, nothing is sent) or `smtp`. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_USE_TLS` | Sender account. Never commit these. |
| `MAIL_FROM` | From address. |
| `APP_BASE_URL` | Used for links inside e-mails, e.g. `https://faceskin.example`. |

### Preview mode vs delivered

In `preview` mode (the default) every e-mail is written to `instance/mail_preview/*.eml` and `*.html`, the delivery record
says `mode=preview, status=previewed`, and **nothing leaves the computer**. Only `MAIL_MODE=smtp` with a configured host
records `mode=smtp, status=sent`. **No real e-mail has been sent during development.** Real sending needs the sender
account that you configure and approve.

## Running the reminder worker

Reminders live in the database (`EmailReminderJob`). A separate process checks for due jobs:

- Windows: double-click `start_worker.bat` (loops forever) or schedule `python worker.py --once` every few minutes in Task Scheduler.
- Any OS: `python worker.py --interval 60`, or `flask send-reminders` from cron.

Jobs are claimed atomically (no duplicates even with two workers), retried after 5 and 30 minutes (max 3 attempts),
and a job claimed by a worker that crashed is released after 10 minutes. **Reminders are only sent while the web server
(for the database) and the worker are running; if the computer is off, the reminder is sent when the worker next runs.**

## Reminder reliability (verified with a simulated clock)

`modules/clock.py` lets tests move time forward, so Day 7 is checked without waiting a week
(`tests/test_accounts.py`, `tests/test_reminder_reliability.py`). Verified behaviours:

| Behaviour | How it is checked |
|---|---|
| Day-7 date and the default 09:00 Asia/Kolkata time (03:30 UTC) | job `run_at` equals plan end date 09:00 IST |
| Changing the reminder time or the timezone in the profile moves the pending job (no duplicate row) | 09:00 -> 18:30, India -> London |
| Nothing is sent one minute early; it is sent one minute after the due time | simulated clock |
| Consent: no job exists until reminders are switched on; unverified e-mail never receives one | tests |
| No duplicates, even with two workers (one atomic database update claims a job) | tests |
| A worker that was off (or a computer that was switched off) sends the missed reminder once when it starts again | clock moved 12 days |
| A worker that crashed mid-send: the claim is released after 10 minutes and the job is retried | tests |
| Failed sending is retried after 5 and 30 minutes, then marked failed (3 attempts) | tests |
| Replacing the plan, opting out, the unsubscribe link, or deleting the account cancels pending jobs | tests |
| Verification, reset and Day-7 e-mails are written in the profile language (Tamil, Hindi, Telugu) | script check on the subject and body |
| The reminder is sent while nobody is signed in and no browser is open (`worker.py --once`) | test signs out first |
| The Day-7 e-mail contains no skin, health or password data | test |
| SMTP password never appears in logs or in the stored delivery record | test with a failing fake SMTP server |

**What the worker needs.** The reminder is sent by `worker.py`, not by the browser, so a closed browser does not matter.
The worker must be running on a computer that is switched on and online at the reminder time. If the computer is off,
the reminder is **not** sent; it is sent as soon as the worker starts again. Real sending also needs `MAIL_MODE=smtp`
(see `GMAIL_SMTP_SETUP.md`). In preview mode the e-mail is only written to `instance/mail_preview/`.

**Running it continuously after deployment.** Windows: Task Scheduler "At log on" -> `start_worker.bat`, or every
5 minutes -> `python worker.py --once`. Linux: a systemd service with `Restart=always`, or the cron line
`*/5 * * * * python worker.py --once`. Use the same database and `.env` as the website.

**Timezone rule.** The plan's day boundaries use the timezone saved with the plan when it was created; the reminder
time uses the user's current timezone setting (so moving to another timezone moves the e-mail, not the plan days).

## Database and migrations

The app applies migrations automatically when it starts. Manual commands:

```
flask db upgrade            # create/update tables
flask db migrate -m "msg"   # after changing models.py
```

For PostgreSQL set `FACESKIN_DATABASE_URL` and run `flask db upgrade`.

## Tests

`tests/test_accounts.py` (registration, login, hashing, verification, reset, CSRF, rate limiting, isolation/IDOR,
persistence, time zones, reminder scheduling, duplicates, retry, opt-out, renewal, deletion, language) and
`tests/test_multilingual.py` (catalogues, pages, JavaScript messages, PDFs in all four languages).

## Known limitations

- E-mail delivery has not been tested against a real SMTP server (preview mode only).
- Translations are unreviewed drafts (see `MULTILINGUAL_SUPPORT.md`).
- Reminders need the worker running.
- Browser tests were done in Chrome (desktop and mobile widths) only.
