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
