# Accounts, languages and planner: test results

- Automated tests: `pytest tests` -> 406 passed (339 earlier tests + accounts, security, reminders, multilingual and PDF tests).
- Real-browser tests (Chrome via Playwright, desktop 1440x900 and mobile 390x844): 38/38 checks passed
  (`browser_test_results.json`): register/login/forgot pages, generic login error, registration, plan creation, tick saved
  after reload, switching to Tamil/Hindi/Telugu keeps the plan and ticks, no horizontal overflow, dark mode, a second
  account gets 404 for the first account's plan, anonymous visitors are sent to sign-in, no console errors.
- Screenshots of every new page (desktop_*, mobile_*) are in this folder.
- Security tests are in `tests/test_accounts.py` (CSRF, rate limit, hashing, single-use reset, safe redirects, isolation).
- Not tested: a real SMTP server (preview mode only), browsers other than Chrome, native-speaker review of translations.
