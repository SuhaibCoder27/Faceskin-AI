# FaceSkin AI design system

The whole interface is styled by one file, `static/css/fs.css`, with no CSS framework. Bootstrap and the Bootstrap icon font
were removed in the redesign. Behaviour lives in small plain-JavaScript files under `static/js/`.

## Tokens (top of `fs.css`)

| Group | Tokens | Notes |
|---|---|---|
| Colour (light) | `--c-bg #F8F7F4`, `--c-bg-alt #E4EAE3`, `--c-accent #527563`, `--c-text #222C28`, `--c-sand #DCC3B0`, plus `--c-muted`, `--c-line`, `--c-surface` | Palette from the brief |
| Colour (dark) | Same names, set under `:root[data-theme="dark"]` | Accent lightened to `#8FB9A3` so text stays readable |
| Region colours | `--region-forehead` ... `--region-chin` | Used on the face viewer, chips and charts; they change with the theme |
| Type | `--font-serif` Playfair Display (headings), `--font-sans` Manrope (text), sizes `--fs-xs` to `--fs-3xl` | Tamil falls back to Noto Sans Tamil or Nirmala UI |
| Spacing | `--s-1` (4 px) to `--s-9` | One scale for every gap |
| Shape | `--r-sm` 6 px (fields), `--r-md` 12 px (photos, panels), `--r-pill` (buttons and chips) | Three radii only |
| Shadow | `--shadow-soft` | Used rarely; layout relies on whitespace and hairlines |
| Motion | `--t-fast` 140 ms, `--t-base` 260 ms, `--t-slow` 560 ms, `--ease` | |
| Breakpoints | 600 px, 900 px, 1200 px | Written into the media queries |

Contrast is checked by `tests/test_redesign.py`: every text and background pair in both themes must reach WCAG AA (4.5:1).

## Components

* **Header and menu**: sticky `.site-header`, text wordmark with a leaf mark, `.primary-nav` on wide screens, a full-height `.nav-sheet` on small screens (closes with Escape).
* **Buttons**: `.btn` (filled), `.btn-quiet` (outline), `.btn-danger`, `.link-arrow`.
* **Form controls**: `.field`, `.choices` + `.choice` (radio and checkbox chips; the real input stays in the page for keyboard and screen readers), `.check`.
* **Notes**: `.note` (quiet left rule) and `.note-warn` (sand panel) for cautions. `.source` is a small labelled dot (Measured, Model prediction, General advice) that replaces coloured badges.
* **Disclosure**: `details.disclosure` for Technical details.
* **Layout helpers**: `.container`, `.section`, `.split`, `.grid-2`, `.grid-3`, `.stack`, `.cluster`.
* **Plan pieces**: `.item` (name left, instructions right), `.routine-steps`, `.timeline`, `.week` / `.day` / `.tick`, `.meal`, `.plan-tabs`, `.anchor-nav`.
* **Capture**: `.stage` (photo or camera frame), `.stage-guide` (face oval), `.scan-line`, `.status-steps`.
* **Photography**: `.photo` (4:3 crop, caption, credit link). Illustrations are inline SVGs from `templates/partials/art/`.

## Motion

| Interaction | How | Reduced motion |
|---|---|---|
| Page entrance | 560 ms fade and 10 px rise on `main` | Off |
| Scroll reveal | `IntersectionObserver` adds `.is-visible`; content is visible without JavaScript | Shown at once |
| Face scan line | CSS animation while the upload request is in flight | A still line |
| Region highlight | Fill opacity and stroke width transition | Instant |
| Questionnaire step | 260 ms slide in from the side of travel | Instant |
| Disclosure, menu, planner tick, theme | Short transitions; the tick draws its check mark | Instant |

`prefers-reduced-motion: reduce` sets every animation and transition to about 0 ms.

## Honest status while analysing

`sendPhoto()` in `static/js/app.js` uses a real upload request. The first line shows the actual percentage sent, the second line
stays on "Checking quality and analysing" until the server answers, and "Opening your results" only appears after the server
returns a redirect. If the server refuses the photo, the scan stops and the reasons are shown. Nothing is shown as finished early.

## Pages and files

| Page | Template | Script |
|---|---|---|
| Home | `index.html` | none |
| Upload and webcam | `upload.html`, `scanner.html`, `partials/capture_side.html` | `upload.js`, `scanner.js`, `sendPhoto` in `app.js` |
| Results | `results.html` | `results.js` (+ Chart.js; charts are drawn only when the technical details are opened) |
| Questions | `questions.html` | `wizard.js` |
| Plan | `my_plan.html` | `planner.js` |
| Skincare, diet, exercise, lifestyle, BMI, report | one template each, sharing `macros.html` | `app.js` |
