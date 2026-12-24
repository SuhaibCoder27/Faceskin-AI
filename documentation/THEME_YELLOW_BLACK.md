# Yellow, black and white theme

A visual-only change. Login, accounts, e-mail sending, reminders, database, models, OpenCV analysis, recommendations and
the planner were not touched.

## Palette

| Role | Light | Dark |
|---|---|---|
| Page | `#FFFFFF` | `#0A0A0A` |
| Soft panel | `#FFF9E5` | `#1A1A1A` |
| Card | `#FFFFFF` | `#171717` (charcoal) |
| Text / headings | `#141414` | `#FFFFFF` |
| Secondary text | `#525252` | `#B4B4B4` |
| Borders | `#E5E5E5` | `#2E2E2E` |
| Primary yellow (fills, active indicators) | `#FACC15`, hover `#EAB308` | same |
| Primary button | yellow, black text | yellow, black text |
| Secondary button | black, white text | charcoal `#262626`, white text |
| Links, eyebrows, numbers | black with a yellow underline | yellow |
| Warnings | orange on a light orange panel | orange on a dark panel |
| Errors | red (unchanged) | light red (unchanged) |

Yellow is only ever a **fill** or an underline on a light page; text on yellow is always black. All colours live in
the tokens at the top of `static/css/fs.css` (`--c-accent`, `--c-accent-strong`, `--c-ink` and so on), so dark mode,
the charts (which read the tokens) and every page follow automatically.

Warnings are deliberately orange, not yellow, so they cannot be mistaken for a highlight.

## What changed

* `static/css/fs.css`: tokens, buttons, links, wordmark tile, illustrations (black line art, yellow in dark mode),
  progress bars, notes, day strip, login overlay.
* `static/icons/logo.svg`: yellow tile with a black ring.
* `modules/mailer.py`: black banner with a yellow rule, yellow button with black text, soft-yellow page background.
* `modules/report_generator.py`: black cover banner with a yellow rule, black headings, soft-yellow table headers.
* `tests/test_theme.py`: palette, WCAG AA contrast of every colour pair in light and dark, black text on yellow buttons,
  no old green/ivory colours left, e-mail and PDF colours.

## Checks

* Automated: contrast of each token pair (all at least 4.5:1, focus ring at least 3:1).
* Browser (Chrome, 1440 px and 390 px; light and dark; English, Tamil, Hindi, Telugu; 18 pages): no horizontal overflow,
  no script errors, and no text below WCAG AA contrast. The only item the audit lists is the greyed-out
  "Analyse photo" button before a photo is chosen, which WCAG exempts (disabled controls).
* Screenshots: `documentation/theme/` (`before_*` and `after_*`, plus PDF and e-mail previews).
