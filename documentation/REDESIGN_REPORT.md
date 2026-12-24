# UI/UX redesign report

Branch `redesign/ui-ux` (from `main` at commit 125ccd4). **Not merged and not pushed**, pending the owner's visual approval.
No model, rule, recommendation engine or backend logic was changed. The only Python edits are the PDF styling
(`modules/report_generator.py`) and removal of Bootstrap entries from `scripts/download_models.py`.

## What changed

* **Design system**: one stylesheet (`static/css/fs.css`) with tokens, light and dark themes. See `DESIGN_SYSTEM.md`.
* **Bootstrap and the Bootstrap icon font are removed** (about 400 KB less to load). Layout, controls, tabs, menu and disclosure are now first-party.
* **Navigation**: the sidebar became a slim top bar (Home, Analyse, Results, My wellness plan, About) with a full-screen menu on phones and a plan sub-navigation on plan pages.
* **Home**: asymmetric editorial hero, a four-step "How it works", four alternating "What is in your plan" rows, privacy statement, footer. No testimonials, counts or accuracy claims.
* **Upload and scanner**: a single photo stage with drag-and-drop or webcam, face-position oval, real upload progress, an animated scan line while the server works, retake or replace.
* **Results**: the face is the focus; region chips and the face itself select a region; the numbers for one region sit beside it. Photo model predictions (including the experimental Acne V2 panel) and the regional charts are inside collapsible Technical details. All limitations and the "not used until you accept it" wording are kept.
* **Questionnaire**: five steps with a progress bar, Back and Next, required-field checks, keyboard support. It is still one HTML form, so every field and server-side check is unchanged, and it works without JavaScript.
* **Plan pages**: skincare, diet (day tabs), exercise, lifestyle, BMI, report, and the combined wellness plan (sticky section links, product and face-pack items, timeline, weekly planner with animated ticks).
* **PDF**: new cover banner, serif headings, hairline tables, consistent spacing, and `KeepTogether` blocks so headings are never left alone at the bottom of a page.
* **Tamil**: two new translations (Analyse, theme switch label). The interface was checked in Tamil.

## Preserved (unchanged)

Flask routes, CSRF checks and the Content-Security-Policy; OpenCV analysis, skin masking and quality checks; Acne V1 default and the developer-only V2 panel; the skin-type questionnaire; all recommendation, allergy and safety logic; timetable editing; planner ticks (still in `localStorage`); PDF content.

## Tests

* Existing suite: 325 tests, unchanged and passing with the new templates.
* New `tests/test_redesign.py` (14 tests): WCAG AA contrast for all text pairs in both themes, tokens, reduced-motion and print rules, every referenced static file exists, every photo has an attribution row, icon symbols exist, no external URLs or inline scripts, Bootstrap is gone, one `h1` and skip link per page, questionnaire has 5 steps and one form, upload status is real, alt text present.
* Browser run (`scripts/browser_ui_check.py`, Chrome through Playwright): 27 checks, all passed, 0 console errors or failed requests. It covers images and fonts loading, the upload flow and status, region selection, layer toggles, charts, the five-step questionnaire (blocking, Back, submit), the planner (tick, persistence, reset), timetable editing, diet day tabs, dark mode, Tamil, skip link, no horizontal overflow at 360, 390, 430, 768, 1024, 1280 and 1440 px on 16 pages, mobile menu with Escape, and reduced motion.

## Evidence

`documentation/redesign/compare/` has before-and-after images of all 16 pages at desktop (1440 px) and mobile (390 px).
`documentation/redesign/pdf_report_pages.jpg` shows all 8 PDF pages.

## Limitations

* **No live real-face test.** The only licensed face available is the 90 px NASA test portrait, so the browser run used a preview server with the face-size and blur limits relaxed (`scripts/` and the scratch launcher only; app defaults are untouched). A real selfie through the normal limits is not tested.
* **Webcam not tested.** There is no camera in the test browser. The scanner's camera code was only restyled, not changed, but its camera, capture and retake steps were not exercised.
* **No hero portrait, product or yoga photographs.** See `VISUAL_ASSETS.md`: no suitable, consistently styled, rights-clear images were found, so original line illustrations are used there. Five CC BY-SA photographs (food and ingredients) are used with credit.
* Photographs need a human check for taste: food and produce pictures are labelled as general, not as the user's meals.
* Only Chrome was tested. Safari and Firefox were not.
* Animation performance was judged by behaviour (no jank in the run, no layout shift observed), not profiled with a performance trace.
* Chart.js is still the charting library (kept, only drawn on demand).
