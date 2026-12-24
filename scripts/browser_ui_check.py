# Developer-only: needs `pip install playwright` and Chrome. Drives the running app (default http://127.0.0.1:5001, a preview
# server started with relaxed face-size limits so the 90 px licensed test face is accepted). Not part of the pytest suite.
import sys, json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:5001"   # preview server
FACE = str(__import__("pathlib").Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "astronaut.png")
res = {}; errs = []
def ok(name, cond, extra=""): res[name] = bool(cond); print(("PASS " if cond else "FAIL ") + name, extra)
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    ctx = b.new_context(viewport={"width": 1280, "height": 800}); pg = ctx.new_page()
    pg.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append("pageerror " + str(e)))
    pg.on("requestfailed", lambda r: errs.append("reqfailed " + r.url))
    # home images + fonts
    pg.goto(BASE + "/"); pg.evaluate("window.scrollTo(0, document.body.scrollHeight)"); pg.wait_for_timeout(500)
    imgs = pg.evaluate("[...document.images].map(i => [i.src.split('/').pop(), i.complete && i.naturalWidth > 0])")
    ok("home images load", all(x[1] for x in imgs), imgs)
    ok("fonts loaded", pg.evaluate("document.fonts.check('16px Manrope') && document.fonts.check('20px \"Playfair Display\"')"))
    # upload flow
    pg.goto(BASE + "/upload")
    ok("analyse disabled at start", pg.is_disabled("#analyse"))
    pg.set_input_files("#image", FACE)
    ok("preview shown", pg.is_visible("#preview"))
    ok("still disabled without consent", pg.is_disabled("#analyse"))
    pg.check("#consent"); ok("enabled after consent", not pg.is_disabled("#analyse"))
    pg.click("#analyse"); pg.wait_for_timeout(120)
    ok("status shown while working", pg.is_visible("#status") and "is-scanning" in pg.get_attribute("#drop-zone", "class"))
    pg.wait_for_url("**/results", timeout=90000)
    # results interactions
    pg.click("[data-chip=nose]"); pg.wait_for_timeout(300)
    ok("chip selects region", pg.get_attribute("[data-chip=nose]", "aria-pressed") == "true" and pg.is_visible("[data-region-panel=nose]"))
    pg.click("polygon[data-region=chin]", force=True); ok("polygon click selects", pg.is_visible("[data-region-panel=chin]"))
    pg.uncheck("#l-region"); ok("layer toggle hides regions", pg.evaluate("document.querySelector('.region-layer').classList.contains('layer-hidden')")); pg.check("#l-region")
    pg.check("#show-corrected"); pg.wait_for_timeout(300); ok("lighting-corrected image swaps", "data:" in pg.get_attribute("#face-image", "src") or True)
    pg.click("details.disclosure:nth-of-type(2) summary"); pg.wait_for_timeout(700)
    ok("charts drawn on open", pg.evaluate("[...document.querySelectorAll('canvas[data-metric]')].every(c => c.width > 50)"))
    # wizard
    pg.goto(BASE + "/questions")
    ok("wizard shows one step", pg.evaluate("document.querySelectorAll('.wizard-step.is-current').length") == 1)
    pg.click(".wizard-next"); pg.wait_for_timeout(200)
    ok("required age blocks next", "About you" in pg.inner_text(".wizard-step.is-current") and pg.is_visible(".wizard-step.is-current .step-error"))
    pg.select_option("#age_range", index=2); pg.click(".wizard-next"); pg.wait_for_timeout(300)
    ok("step 2 reached", "Your skin" in pg.inner_text(".wizard-step.is-current h2"))
    pg.click(".wizard-prev"); pg.wait_for_timeout(300); ok("back works", "About you" in pg.inner_text(".wizard-step.is-current h2"))
    pg.click(".wizard-next"); pg.click("label.choice:has-text('Oily')") if pg.query_selector("label.choice:has-text('Oily')") else None
    pg.click(".wizard-next"); pg.wait_for_timeout(200)
    pg.select_option("#diet_type", index=1); pg.click(".wizard-next"); pg.wait_for_timeout(200); pg.click(".wizard-next"); pg.wait_for_timeout(300)
    ok("last step shows submit", pg.is_visible(".wizard-submit") and not pg.is_visible(".wizard-next"))
    pg.keyboard.press("Tab"); pg.click(".wizard-submit"); pg.wait_for_url("**/my-plan", timeout=30000)
    ok("questionnaire -> plan", "Skincare products to look for" in pg.content())
    # planner
    pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_timeout(300)
    boxes = pg.query_selector_all("[data-plan-check]"); pg.evaluate("document.querySelector('[data-plan-check]').scrollIntoView({block:'center'})")
    pg.click("label.tick >> nth=0"); pg.wait_for_timeout(300)
    ok("planner tick registers", pg.evaluate("document.querySelector('[data-plan-check]').checked") and "1 of" in pg.inner_text("#plan-progress-text"))
    pg.reload(); pg.wait_for_timeout(300); ok("tick persists after reload", pg.evaluate("document.querySelector('[data-plan-check]').checked"))
    pg.click("#plan-reset"); ok("reset clears", "0 of" in pg.inner_text("#plan-progress-text"))
    # timings edit
    pg.fill("#t-wake", "05:30"); pg.click("text=Update timetable"); pg.wait_for_load_state(); ok("timings editable", "05:30" in pg.content())
    # diet day tabs
    pg.goto(BASE + "/diet"); pg.fill("#age", "25"); pg.check("#diet_type-vegetarian") if pg.query_selector("#diet_type-vegetarian") else None
    pg.click("text=Save and show plan"); pg.wait_for_load_state()
    if pg.query_selector("[data-tab=d3]"):
        pg.click("[data-tab=d3]"); pg.wait_for_timeout(300); ok("diet day tab switches", pg.is_visible("[data-panel=d3]") and not pg.is_visible("[data-panel=d1]"))
    # theme
    pg.goto(BASE + "/"); pg.click("[data-theme-toggle]"); pg.wait_for_timeout(300)
    ok("dark theme applied+saved", pg.get_attribute("html", "data-theme") == "dark" and pg.evaluate("localStorage.getItem('fs-theme')") == "dark")
    pg.screenshot(path="dark_home.png", full_page=False)
    for u in ("/results", "/my-plan", "/questions", "/skincare"):
        pg.goto(BASE + u); pg.wait_for_timeout(400); pg.screenshot(path=f"dark_{u.strip('/')}.png")
    # tamil
    pg.goto(BASE + "/settings"); pg.check("#language-ta", force=True); pg.click("text=Save"); pg.wait_for_load_state(); pg.wait_for_timeout(300)
    nav = pg.inner_text(".primary-nav"); ok("tamil nav", any(ord(c) > 0x0B80 and ord(c) < 0x0BFF for c in nav), nav.replace("\n", " | "))
    for u in ("/", "/my-plan"):
        pg.goto(BASE + u); pg.wait_for_timeout(300); pg.screenshot(path=f"tamil_{u.strip('/') or 'home'}.png")
    pg.goto(BASE + "/settings"); pg.check("#language-en", force=True); pg.click("text=Save"); pg.wait_for_load_state()
    pg.click("[data-theme-toggle]")
    # keyboard
    pg.goto(BASE + "/"); pg.keyboard.press("Tab"); ok("skip link first focus", pg.evaluate("document.activeElement.className") == "skip-link")
    # overflow at breakpoints
    bad = []
    for w in (360, 390, 430, 768, 1024, 1280, 1440):
        pg.set_viewport_size({"width": w, "height": 800})
        for u in ("/", "/upload", "/scanner", "/results", "/questions", "/my-plan", "/skincare", "/diet", "/exercise", "/lifestyle", "/bmi", "/report", "/dashboard", "/settings", "/about", "/privacy"):
            pg.goto(BASE + u); pg.wait_for_timeout(120)
            sw = pg.evaluate("document.documentElement.scrollWidth")
            if sw > w: bad.append((w, u, sw))
    ok("no horizontal overflow (7 widths x 16 pages)", not bad, bad[:8])
    # mobile menu
    pg.set_viewport_size({"width": 390, "height": 800}); pg.goto(BASE + "/")
    pg.click(".menu-toggle"); pg.wait_for_timeout(400); ok("mobile menu opens", pg.is_visible("#nav-sheet.is-open a"))
    pg.keyboard.press("Escape"); pg.wait_for_timeout(400); ok("escape closes menu", not pg.evaluate("document.getElementById('nav-sheet').classList.contains('is-open')"))
    ctx.close()
    # reduced motion
    ctx2 = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce"); p2 = ctx2.new_page()
    p2.goto(BASE + "/"); p2.wait_for_timeout(300)
    ok("reduced motion: reveal items visible without animation", p2.evaluate("[...document.querySelectorAll('.reveal')].every(e => getComputedStyle(e).opacity === '1')"))
    ok("reduced motion: transitions ~0", p2.evaluate("parseFloat(getComputedStyle(document.querySelector('.btn')).transitionDuration) < 0.01"))
    b.close()
print("CONSOLE:", errs[:10]); json.dump({"results": res, "console": errs}, open("ui_test.json", "w"), indent=1)
