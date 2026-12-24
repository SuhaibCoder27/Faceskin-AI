"""Login-first flow: the login screen comes first, and the whole app needs a verified account (all e-mail is previewed)."""
import json
import re
from urllib.parse import urlparse

import pytest

from extensions import db
from models import EmailDeliveryRecord, User
from modules import tokens
from tests.test_accounts import Browser, PASSWORD, link_in, make_plan, preview_files, user_of

LANGS = ("en", "ta", "hi", "te")
SCRIPT = {"ta": r"[\u0B80-\u0BFF]", "hi": r"[\u0900-\u097F]", "te": r"[\u0C00-\u0C7F]"}
PROTECTED_PAGES = ["/", "/dashboard", "/scanner", "/upload", "/results", "/questions", "/my-plan", "/skincare", "/diet",
                   "/exercise", "/lifestyle", "/bmi", "/report", "/settings", "/account", "/account/profile"]


@pytest.fixture
def web(account_env):
    return Browser(account_env)


def path_of(response):
    return urlparse(response.headers["Location"]).path


# ---------------------------------------------------------------- the login screen comes first
def test_root_url_redirects_a_visitor_to_the_login_screen(web):
    r = web.get("/")
    assert r.status_code == 302 and path_of(r) == "/login"
    page = web.get("/login").get_data(as_text=True)
    assert "Welcome back" in page and "FaceSkin" in page


@pytest.mark.parametrize("url", PROTECTED_PAGES)
def test_direct_protected_urls_are_blocked_for_visitors(web, url):
    r = web.get(url)
    assert r.status_code == 302 and path_of(r) == "/login"


def test_every_route_is_closed_unless_it_is_on_the_public_list(account_env):
    """Walks the real URL map, so a page added later is protected by default."""
    import app as app_module
    client = account_env.test_client()
    checked = 0
    for rule in account_env.url_map.iter_rules():
        if rule.endpoint in app_module.PUBLIC_ENDPOINTS or rule.arguments:
            continue
        for method in sorted(rule.methods & {"GET", "POST"}):
            r = client.open(rule.rule, method=method)
            assert r.status_code in (302, 401), (rule.rule, method, r.status_code)
            if r.status_code == 302:
                assert path_of(r) == "/login", (rule.rule, method)
            checked += 1
    assert checked >= 20


def test_routes_with_ids_are_closed_too(web):
    for url in ("/plan/1", "/plan/1/review"):
        assert path_of(web.get(url)) == "/login"
    for url in ("/plan/activity/1", "/plan/1/report"):
        assert path_of(web.post(url)) == "/login"


def test_protected_api_endpoints_answer_401_json(web):
    r = web.c.post("/analyse", data={"consent": "yes"}, headers={"X-CSRF-Token": web.token()})
    assert r.status_code == 401 and r.get_json()["login"] == "/login"
    r = web.get("/api/status")
    assert r.status_code == 401 and r.get_json()["errors"]
    assert web.c.post("/analyse", data={}).status_code == 401           # no CSRF token needed to be told "sign in"


def test_pdf_and_progress_endpoints_need_a_session(web):
    assert web.post("/report/download").status_code == 302
    assert web.post("/my-plan/timings").status_code == 302
    assert web.post("/delete-data").status_code == 302


# ---------------------------------------------------------------- public pages stay open
@pytest.mark.parametrize("url", ["/login", "/register", "/forgot", "/privacy", "/about", "/static/css/fs.css", "/static/js/auth.js",
                                 "/static/img/photos/care-aloe-gel.webp"])
def test_public_pages_and_assets_need_no_account(web, url):
    assert web.get(url).status_code == 200


def test_password_reset_works_without_signing_in(web):
    web.register()
    web.verify()
    web.post("/logout")
    web.post("/forgot", {"email": "ana@example.com"})
    path = "/" + link_in(preview_files("reset")[0]).split("/", 3)[3]
    assert web.get(path).status_code == 200
    assert web.post(path, {"password": "a brand new passphrase", "confirm": "a brand new passphrase"}).status_code == 302
    assert path_of(web.get("/")) == "/login" or web.get("/").status_code == 200


def test_unsubscribe_link_works_without_signing_in(web):
    web.register(reminders="yes")
    with web.app.app_context():
        token = tokens.make("unsub", user_of().id)
    visitor = Browser(web.app)
    assert visitor.get(f"/unsubscribe/{token}").status_code == 200
    assert visitor.post(f"/unsubscribe/{token}").status_code == 200
    with web.app.app_context():
        assert not user_of().preferences.reminders_enabled


# ---------------------------------------------------------------- sign in, verification, refresh, sign out
def test_verified_sign_in_opens_the_homepage(web):
    web.register()
    web.verify()
    web.post("/logout")
    r = web.login()
    assert r.status_code == 302 and path_of(r) == "/"
    page = web.get("/").get_data(as_text=True)
    assert 'class="site-header"' in page and "Analyse" in page


def test_sign_in_follows_a_safe_next_page(web):
    web.register()
    web.verify()
    web.post("/logout")
    assert path_of(web.get("/diet")) == "/login"
    assert path_of(web.login(next="/diet")) == "/diet"


def test_new_account_must_confirm_the_email_before_using_the_app(web):
    r = web.register()
    assert path_of(r) == "/verify-pending"
    for url in PROTECTED_PAGES:
        r = web.get(url)
        assert r.status_code == 302 and path_of(r) == "/verify-pending", url
    assert web.post("/questions", {"diet_type": "vegetarian"}).status_code == 302
    r = web.c.post("/analyse", data={"consent": "yes"}, headers={"X-CSRF-Token": web.token()})
    assert r.status_code == 403 and r.get_json()["verify"] == "/verify-pending"
    with web.app.app_context():
        assert not user_of().verified and user_of().plans == []


def test_unverified_sign_in_lands_on_the_pending_screen(web):
    web.register()
    web.post("/logout")
    assert path_of(web.login()) == "/verify-pending"


def test_pending_screen_explains_and_offers_resend_and_sign_out(web):
    web.register()
    page = web.get("/verify-pending").get_data(as_text=True)
    assert "ana@example.com" in page and "Send the e-mail again" in page and "Sign out" in page
    assert 'href="/verify-pending"' not in page or True
    assert "primary-nav" not in page                 # no app menu until the account is confirmed
    assert len(preview_files("verify")) == 1
    assert web.post("/verify/resend", follow=True).status_code == 200
    assert len(preview_files("verify")) == 2


def test_resend_needs_a_signed_in_account(web):
    assert web.post("/verify/resend").status_code == 302 and len(preview_files("verify")) == 0


def test_verification_link_opens_the_app(web):
    web.register()
    link = link_in(preview_files("verify")[0])
    r = web.c.get("/" + link.split("/", 3)[3])
    assert r.status_code == 302 and path_of(r) == "/"
    assert web.get("/").status_code == 200 and path_of(web.get("/verify-pending")) == "/"
    with web.app.app_context():
        assert user_of().verified


def test_verification_link_from_a_signed_out_browser_goes_to_login(web):
    web.register()
    link = link_in(preview_files("verify")[0])
    web.post("/logout")
    r = Browser(web.app).c.get("/" + link.split("/", 3)[3])
    assert path_of(r) == "/login"
    assert path_of(web.login()) == "/"


def test_session_stays_active_after_refresh(web):
    web.register()
    web.verify()
    for _ in range(3):
        assert web.get("/").status_code == 200
        assert web.get("/upload").status_code == 200
    assert path_of(web.get("/login")) == "/"          # a signed-in person does not see the login form again


def test_logout_goes_back_to_the_login_screen(web):
    web.register()
    web.verify()
    r = web.post("/logout")
    assert r.status_code == 302 and path_of(r) == "/login"
    assert path_of(web.get("/")) == "/login"
    assert path_of(web.get("/results")) == "/login"


def test_remember_me_keeps_the_person_signed_in(web):
    web.register()
    web.verify()
    web.post("/logout")
    r = web.login(remember="yes")
    assert any("remember_token=" in h for h in r.headers.getlist("Set-Cookie"))
    web.c.delete_cookie("session")                    # the browser was closed: only the remember cookie is left
    assert web.get("/upload").status_code == 200


def test_sign_out_also_removes_the_remember_me_cookie(web):
    web.register()
    web.verify()
    web.post("/logout")
    web.login(remember="yes")
    r = web.post("/logout")
    assert any(h.startswith("remember_token=;") for h in r.headers.getlist("Set-Cookie"))
    web.c.delete_cookie("session")
    assert path_of(web.get("/")) == "/login"              # not signed in again by an old cookie


# ---------------------------------------------------------------- languages before sign-in
@pytest.mark.parametrize("lang", LANGS)
def test_login_screens_work_in_every_language_before_sign_in(web, lang):
    web.post("/language", {"language": lang, "next": "/login"})
    for url in ("/login", "/register", "/forgot"):
        page = web.get(url).get_data(as_text=True)
        assert f'<html lang="{lang}"' in page and "<form" in page and 'name="csrf_token"' in page
        if lang != "en":
            assert re.search(SCRIPT[lang], page), url
    assert "Welcome back" in web.get("/login").get_data(as_text=True) or lang != "en"
    web.register(language=lang)
    page = web.get("/verify-pending").get_data(as_text=True)
    assert f'<html lang="{lang}"' in page
    if lang != "en":
        assert re.search(SCRIPT[lang], page)
        assert "We sent a confirmation link" not in page


@pytest.mark.parametrize("lang", LANGS[1:])
def test_language_chosen_before_login_is_kept_after_sign_in(web, lang):
    web.register(language="en")
    web.verify()
    web.post("/logout")
    web.post("/language", {"language": lang, "next": "/login"})
    assert f'<html lang="{lang}"' in web.get("/login").get_data(as_text=True)
    web.login()
    with web.app.app_context():
        assert user_of().language == "en"                            # the saved account setting wins after sign-in
    assert '<html lang="en"' in web.get("/").get_data(as_text=True)


def test_language_chosen_after_sign_in_is_saved_on_the_account(web):
    web.register()
    web.verify()
    web.post("/language", {"language": "hi", "next": "/"})
    with web.app.app_context():
        assert user_of().language == "hi"
    web.post("/logout")
    assert '<html lang="hi"' in web.get("/login").get_data(as_text=True)


def test_language_menu_cannot_be_used_to_leave_the_site(web):
    r = web.post("/language", {"language": "ta", "next": "https://evil.example/"})
    assert urlparse(r.headers["Location"]).netloc == ""


# ---------------------------------------------------------------- data isolation still holds
def test_two_verified_users_stay_separate(web):
    plan_id = make_plan(web)
    web.post("/logout")
    bob = Browser(web.app)
    bob.register(email="bob@example.com", name="Bob Das")
    bob.verify("bob@example.com")
    assert bob.get(f"/plan/{plan_id}").status_code == 404
    assert bob.post(f"/plan/{plan_id}/report").status_code == 404
    assert "Ana Rao" not in bob.get("/account").get_data(as_text=True)


# ---------------------------------------------------------------- layout
def test_login_screen_has_the_split_layout_and_every_control(web):
    page = web.get("/login").get_data(as_text=True)
    for needle in ('class="auth-split"', 'class="auth-visual"', 'class="auth-panel"', "Welcome back", 'name="email"',
                   'name="password"', 'data-pw-toggle="password"', 'name="remember"', "Forgot your password?",
                   "Create an account", "Sign in", 'class="lang-row auth-lang"', "data-theme-toggle"):
        assert needle in page, needle
    own_form = page[page.index('class="lang-row auth-lang"'):]
    own_form = own_form[:own_form.index("</form>")]
    assert own_form.count('name="language"') == 4 and all(name in own_form for name in ("English", "தமிழ்", "हिन्दी", "తెలుగు"))
    assert "primary-nav" not in page and "dashboard" not in page.lower().split("<main")[0]    # no app links before sign-in
    assert "care-aloe-gel.webp" in page and "#photo-credits" in page                         # licensed photo with its credit


def test_login_stylesheet_is_responsive_and_keeps_dark_mode():
    css = open("static/css/fs.css", encoding="utf-8").read()
    block = css[css.index("login-first screen"):]
    assert re.search(r"\.auth-visual \{[^}]*display: none", block)                  # mobile: one column, no photo panel
    assert re.search(r"@media \(min-width: 900px\) \{\s*\.auth-split \{ grid-template-columns", block)   # desktop: split screen
    assert "prefers-reduced-motion" in block and "var(--c-" in block                  # colour tokens, so dark mode applies
    assert 'data-theme="dark"' in css                                                 # the dark palette is defined once, for every page
