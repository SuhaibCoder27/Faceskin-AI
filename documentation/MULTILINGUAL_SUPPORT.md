# Multilingual support (English, Tamil, Hindi, Telugu)

## Status in one paragraph

FaceSkin AI can be shown in English, Tamil (தமிழ்), Hindi (हिन्दी) and Telugu (తెలుగు). The Tamil, Hindi and Telugu
texts were **drafted by the development assistant, not by a paid translation service, and have not been reviewed by native speakers.** They are good enough to use and demonstrate, but wording, medical-sounding phrases and tone must be
checked by a fluent reader before the application is used by real people. Anything not yet translated is shown in
English instead of being left blank.

## How it works (simple explanation)

1. Every piece of English text has a matching entry in `data/i18n/ta.json`, `hi.json`, `te.json`
   (English sentence -> translated sentence). No online or paid translation service is used.
2. After a page is built, `modules/i18n.py` swaps the English text in the page for the translated text
   (`translate_html`). This also covers button labels, placeholders and accessibility labels.
3. Sentences with changing parts (names, numbers, dates) use `{placeholder}` entries, for example `Hello, {name}`.
4. Messages written in JavaScript (photo upload, camera, questionnaire steps) are passed to the browser in a
   `<meta name="fs-i18n">` tag and looked up by the helper `__()` in `static/js/app.js`.
5. The PDF uses the same catalogues. Noto Sans Tamil / Devanagari / Telugu fonts are embedded, and ReportLab's
   HarfBuzz shaping is switched on so joined letters and vowel signs are drawn correctly.
6. The chosen language is saved in the user's profile (signed-in users) or in the session/cookie (visitors).
   Switching language never touches the plan, answers or progress, which are stored separately.

Selector: the globe menu in the desktop header and the "Language" group in the mobile menu (also on the Settings page).

## Coverage (measured by `scripts/translation_coverage.py`)

| Part of the app | Strings needing translation | Tamil fully | Hindi fully | Telugu fully |
|---|---|---|---|---|
| Visible page text (templates, forms, account pages, emails, PDF headings) | 923 | 733 (79%) | 722 (78%) | 722 (78%) |
| Messages written in the Python code (validation, errors) | 49 | 46 (93%) | 46 (93%) | 46 (93%) |
| Recommendation data (product, face-pack and exercise rule sentences in `data/*.json`) | 425 | 4 (0%) | 4 (0%) | 4 (0%) |

"Partly" translated sentences (about 90-100 per language) show the known words in the local language and keep the rest in
English. The long recommendation-rule sentences in the data files are the weakest area: most of them still appear in
English in Tamil/Hindi/Telugu. This is a known limitation, not a hidden one.

Deliberately **not translated**: brand and technology names (FaceSkin AI, OpenCV), numbers, units, and dish/ingredient
names (Idli, Sambar, Paneer...), which are shown in their familiar Roman spelling.

## Fonts and licences

Noto Sans Tamil, Noto Sans Devanagari and Noto Sans Telugu (SIL Open Font License 1.1) are stored in
`static/fonts/` (web, woff2) and `static/fonts/pdf/` (PDF, ttf). No font is loaded from a third-party server.

## Adding or correcting a translation

1. Edit (or add a tuple to) a file in `scripts/i18n_entries/part*.py`: `("English text", "Tamil", "Hindi", "Telugu")`.
   Keep every `{placeholder}` exactly as in English.
2. Run `python -X utf8 scripts/build_catalogues.py` to regenerate `data/i18n/*.json`.
3. Run `python -X utf8 scripts/translation_coverage.py` to see the coverage figures.
4. Run `pytest tests/test_multilingual.py`.

## Review checklist for native speakers

- Medical disclaimer, privacy notice and consent wording (`Medical disclaimer`, `Model limitations`).
- Skin-condition names and advice sentences.
- E-mail texts, including the Day-7 subject line.
- Gender-neutral and respectful forms of address.
