# Developer-only: needs `pip install playwright` and Chrome. Drives the running app (default http://127.0.0.1:5001, a preview
# server started with relaxed face-size limits so the 90 px licensed test face is accepted). Not part of the pytest suite.
import sys, os
from playwright.sync_api import sync_playwright
BASE, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
FACE = str(__import__("pathlib").Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "astronaut.png")
PAGES = ["/", "/upload", "/scanner", "/results", "/questions", "/my-plan", "/skincare", "/diet", "/exercise", "/lifestyle", "/bmi", "/report", "/dashboard", "/settings", "/about", "/privacy"]
SIZES = {k: v for k, v in {"desktop": (1440, 900), "mobile": (390, 844)}.items() if k in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["desktop", "mobile"])}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    for tag, (w, h) in SIZES.items():
        ctx = b.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
        pg = ctx.new_page(); errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE + "/upload")
        pg.set_input_files("#image", FACE); pg.check("#consent")
        pg.click("#analyse"); pg.wait_for_url("**/results", timeout=90000)
        # answer questionnaire through the real form
        pg.goto(BASE + "/questions")
        pg.evaluate("""() => {
          const f = document.querySelector('form[data-wizard]');
          f.age_range.selectedIndex = 2; f.diet_type.selectedIndex = 1;
          const pick = (n, v) => { const e = f.querySelector(`input[name=${n}][value=${v}]`); if (e) e.checked = true; };
          pick('sensitivity','no'); pick('skin_feel','shiny_tzone'); pick('tight_after_wash','no');
        }""")
        pg.evaluate("document.querySelector('form').requestSubmit()")
        pg.wait_for_load_state()
        for url in PAGES:
            pg.goto(BASE + url); pg.wait_for_timeout(600)
            for y in range(0, pg.evaluate("document.body.scrollHeight"), 500):
                pg.evaluate(f"window.scrollTo(0,{y})"); pg.wait_for_timeout(60)
            pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(900)
            name = (url.strip("/") or "home").replace("/", "_")
            pg.screenshot(path=f"{OUT}/{tag}_{name}.png", full_page=True)
        print(tag, "console errors:", errs[:5])
    b.close()
