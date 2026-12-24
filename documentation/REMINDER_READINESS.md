# Day-7 reminder readiness

Audited with isolated test data, preview mode and a simulated clock. **No real e-mail was sent, no existing user's plan date
was changed, the computer clock was not touched.** New tests: `tests/test_reminder_readiness.py` (14 cases, all pass), on top of the
existing `tests/test_reminder_reliability.py` and the reminder tests in `tests/test_accounts.py`.

| Check | Result | How it is tested |
|---|---|---|
| Correct recipient | Pass | two users each get exactly one message, addressed to their own e-mail |
| Correct plan and user association | Pass | every job's plan belongs to the job's user |
| Correct timezone | Pass | Kolkata, London, New York and Sydney: the job is due at 09:00 **local** time on the plan's Day 7 |
| Correct scheduled date | Pass | `plan.end_date = start_date + 6 days`, and the job's local date equals it |
| Reminder consent | Pass | no consent gives no job; withdrawing consent cancels it; an unconfirmed e-mail never gets one |
| Unsubscribe | Pass | the link works without signing in, turns reminders off for **that user only**, and cancels the job |
| Duplicate prevention | Pass | a second worker claiming at the same moment gets nothing; a later pass finds nothing; one delivery record |
| Worker restart recovery | Pass | a claim left behind by a crashed worker is re-queued after 10 minutes and then sent; a worker that was off for 12 days sends once on return |
| Failed delivery and retries | Pass | after a failure it waits 5 minutes, then 30; stops as `failed` after 3 attempts; no e-mail address is kept in the error text |
| Template and links | Pass | the e-mail links to `<APP_BASE_URL>/account` and to a valid unsubscribe link; it holds no plan or health details and no secret |
| Replaced plan | Pass | the old plan's job is cancelled and the new plan gets its own |

No defect was found in the existing reminder code. One gap was closed: there was no way to try the **real Day-7 template** over SMTP
without creating a plan. `flask send-day7-test` does that (below).

## Things to know before relying on it
* **The worker must be running.** `python worker.py` (or `start_worker.bat`). If it is off, the reminder goes out when it is next started.
* **Links use `APP_BASE_URL`.** If it is still `http://127.0.0.1:5000`, a link opened on a phone will not work. Set it to the address
  people really use before real reminders go out.
* The real database currently has 1 pending Day-7 job (due 2026-12-30 03:30 UTC, which is 09:00 IST). With the worker running and
  SMTP configured, that user will get a real reminder then. Check with `python scripts/reminder_status.py` (read-only, prints no address or secret).

## Safe procedure for ONE real Day-7 test reminder (needs your approval first)
1. Tell me the exact recipient address you approve (your own inbox is the safest). I will not send before you do.
2. In `.env`, `MAIL_MODE=smtp` and the SMTP settings must already be set. Run `flask email-status` to see this (it never prints the password).
3. Run, from the project folder:
   `flask send-day7-test --to <approved address> --lang en --confirm`
4. What it does: sends **one** message using the real Day-7 template, subject prefixed `[TEST]`, with a line saying no plan was changed.
   It creates **no** reminder job, plan, delivery record or user change, and does nothing in preview mode or without `--confirm`.
5. Check the inbox (and spam). Tick that the button opens the dashboard and the footer link opens the profile page.
6. Only after that would a real, scheduled reminder be trusted. Until then, real delivery to a real inbox is **not verified**.

## Real Day-7 test run (2026-12-24)
One `[TEST]` Day-7 e-mail was sent with `flask send-day7-test --confirm` to an address approved by the owner. The SMTP server accepted the message. That proves **mail-server acceptance only**; inbox arrival must be confirmed by the recipient. The command changed no plan, user or reminder date (queue unchanged: 1 pending job). Its links use `APP_BASE_URL`, which is still `http://127.0.0.1:5000`, so they only open on the machine that runs the app; set a public address before real users receive reminders.
