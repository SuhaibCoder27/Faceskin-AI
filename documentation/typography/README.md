# Typography verification

Checked in real Chrome (Playwright) on the home, questionnaire and registration pages: 2 widths (1440 px, 390 px) x
4 languages x light and dark = 160 checks, all passing (`typography_results.json`). Each check reads the computed font
weight, confirms the page language, that there is no horizontal scrolling and no console error.

Weights in use (design system unchanged): headings 600 (Indic scripts 700), nav, labels, buttons and form hints 500-600,
body and lead text 400-500, emphasis 700. Nothing above 700. The Tamil, Hindi and Telugu pages use Noto Sans
(Tamil / Devanagari / Telugu) at weights 500-700 from `static/fonts/`, with a taller line height (1.8 body, 1.3-1.4
headings) so vowel signs are never clipped.

Fixed during this check:
- Tamil home page on a phone scrolled sideways by 101 px (the hero illustration column grew with the longer Tamil text).
  The hero grid now allows columns to shrink and the illustration scales (`.hero-grid > * { min-width: 0 }`).
- The largest Tamil/Hindi/Telugu headline broke mid-word on phones; its size on screens under 600 px is now smaller.

Screenshots: `{desktop,mobile}_{en,ta,hi,te}_{light,dark}_home.png`.
