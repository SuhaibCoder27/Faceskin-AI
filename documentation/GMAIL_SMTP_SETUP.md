# Sending real e-mail with Gmail (step by step)

Status: **prepared, not switched on.** The app is in `MAIL_MODE=preview`, so every e-mail is only written to
`instance/mail_preview/`. Nothing is sent to anyone until you do the steps below and approve a sender and a test
recipient. Never paste your Gmail password or app password into chat, a terminal that is logged, a commit or GitHub.
The password lives only in your local `.env`, which Git ignores.

## 1. Choose a dedicated sender account
Make a new Gmail address only for this project (for example a "FaceSkin AI" project mailbox). Do not use your
personal account: the app password gives full sending access to that mailbox. Decide which address will receive the
test e-mail (it can be your own).

## 2. Turn on 2-Step Verification
Google Account > Security > "2-Step Verification" > turn on (phone prompt or authenticator). App passwords only
appear after this is on.

## 3. Create an app password
Google Account > Security > "2-Step Verification" > "App passwords" (or search "App passwords"). Name it
`FaceSkin AI`, create, and copy the 16-character code. Google shows it once. If the option is missing, 2-Step
Verification is off, or the account is a managed work/school account that disallows it.

## 4. Fill in the local `.env`
Copy `.env.example` to `.env` (if you have not) and set these lines. Edit the file in your editor, not in chat:

```
MAIL_MODE=smtp
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USE_TLS=1
SMTP_USERNAME=<the sender Gmail address>
SMTP_PASSWORD=<the 16-character app password, no spaces>
MAIL_FROM=FaceSkin AI <the sender Gmail address>
APP_BASE_URL=http://127.0.0.1:5000
```

Check what the app sees (the password is never printed):

```
flask --app app email-status
```
It must say `mode: smtp`, `SMTP_PASSWORD set: True`. To go back to safe mode at any time set `MAIL_MODE=preview`.
Note: Gmail rewrites the From line to the sender account, so `MAIL_FROM` should be that same address.

## 5. Start the reminder worker
```
start_worker.bat            (Windows; leave the window open)
python worker.py            (any system)
python worker.py --once     (one check, for a scheduler)
```
The worker is a separate program from the website. It reads the same `.env`.

## 6. Send the approved test e-mail
Only after you have approved the sender and the recipient:

```
flask --app app send-test-email --to <approved recipient>              # prints "Nothing sent" (safety)
flask --app app send-test-email --to <approved recipient> --confirm    # sends one message
```
It refuses to send in preview mode. Check the recipient's inbox and spam folder. A failure prints the error type
without the address or password (typical: `SMTPAuthenticationError` = wrong app password or username).

## 7. Test e-mail verification
Register a new account on the site using the approved recipient address. A "Confirm your FaceSkin AI e-mail address"
message arrives; click the link; the profile shows the address as confirmed.

## 8. Test password reset
Sign out, open "Forgot password", enter that address. The reset message arrives (the page says the same thing
whether or not the address exists). The link works once and expires after the configured minutes.

## 9. Test the Day-7 reminder without waiting a week
Generate a plan, turn on reminders in Profile. With the worker running you can simulate time in a development shell
(`modules.clock.set_offset`) as the automated tests do, or set the reminder time a few minutes ahead on the plan's
last day. The real reminder is created for 09:00 (your timezone) on Day 7, sent in your profile language, with a
one-click unsubscribe link.

## Keeping it running after deployment
- Windows: Task Scheduler > create a task "At log on" running `start_worker.bat`, or every 5 minutes running
  `python worker.py --once`.
- Linux server: a systemd service (`ExecStart=/path/venv/bin/python worker.py`, `Restart=always`) or a cron line
  `*/5 * * * * /path/venv/bin/python /path/worker.py --once`.
- Use the same database and `.env` as the website. Run **one** worker; if two run, the database claim still
  stops duplicate e-mails.

**Limits to remember.** Reminders are sent by the worker, not by the browser, so they go out with the browser
closed, but only while the worker is running on a computer that is on and online. If the computer is switched off,
nothing is sent; overdue reminders are sent when the worker starts again. Gmail has daily sending limits (about
500 messages a day for a personal account), which is plenty for a student project but not for a public service.
