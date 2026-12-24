# Login-first flow

FaceSkin AI now opens on the sign-in screen. The homepage and every feature open only for a signed-in account whose
e-mail address has been confirmed.

## What a visitor sees

| Situation | Result |
|---|---|
| Not signed in, opens `/` or any app page | Redirected to `/login` (the page asked for is remembered as `?next=`) |
| Not signed in, calls an API (`/analyse`, `/api/status`) | `401` with a JSON message, no redirect |
| Signed in, e-mail **not** confirmed | Redirected to `/verify-pending`; API calls get `403` |
| Signed in and confirmed | Homepage, all features |
| Signs out | Back to `/login` (the "remember me" cookie is removed too) |
| Already signed in and opens `/login` | Goes straight to the homepage |

Open to everyone: `/login`, `/register`, `/forgot`, `/reset/<token>`, `/verify/<token>`, `/unsubscribe/<token>`,
`/language`, `/privacy`, `/about` and `/static/...`. Signed-in but unconfirmed accounts may also use
`/verify-pending`, `/verify/resend` and `/logout`.

## How it is enforced

One `before_request` function in `app.py` (`require_verified_account`) checks every request on the server. The public
list is `PUBLIC_ENDPOINTS`; everything else is closed by default, so a page added later is protected automatically.
Hiding menu links is only cosmetic. The route-ownership checks (a user can only open their own plans) are unchanged.

"Remember me" uses a long-lived cookie, so a refresh or a new browser session does not ask for the password again.

## Screens

* `templates/account/login.html`: split screen on desktop (photo, brand and headline on the left, form on the right),
  one column on mobile. Show/hide password (`static/js/auth.js`), remember me, forgot password, create account, language
  buttons (English, Tamil, Hindi, Telugu) and the light/dark switch. The photo is the CC BY-SA aloe vera picture already
  credited on the About page.
* `templates/account/pending.html`: tells the person which address was used, how to confirm, and offers
  "Send the e-mail again", "I have confirmed my e-mail address" and "Sign out".
* Before sign-in the header and menu show only the logo, language and theme controls.

## Tests

`tests/test_login_first.py` (55 tests) plus the older tests, which now sign in a verified test account first
(`sign_in()` in `tests/conftest.py`, `Browser.verify()` in `tests/test_accounts.py`). Browser results and screenshots are in
`documentation/login_first/`.

## Limitations

* The translations of the new screens are machine-drafted and not reviewed by native speakers.
* Real Gmail delivery of the verification message from the new pending screen was not re-tested here (preview mode only).
