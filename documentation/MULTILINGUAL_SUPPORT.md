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

## Coverage

There are two measurements. The second is the one that matters to a user.

**1. Runtime audit (`scripts/audit_runtime_translation.py`, also run by `tests/test_multilingual.py`).**
The audit signs in as 40 simulated people (different ages, diets, allergies, skin types, half with a photo), renders every
page that shows generated content (results, skincare, diet, exercise, lifestyle, my plan, account pages) in English, and
checks every sentence against the Tamil, Hindi and Telugu catalogues. Result: **0 untranslated sentences on the web pages
in all three languages** (the only exceptions are the intentional ones listed below). A second audit of 12 generated PDF
reports per language found no English except the intentional exceptions.

**2. Static string count (`scripts/translation_coverage.py`).** It counts every string it can find in templates, data files
and Python code, including ones that are never shown to a person.

| Group | Strings needing translation | Tamil fully | Hindi fully | Telugu fully |
|---|---|---|---|---|
| Visible page text (templates, forms, account pages, emails) | 922 | about 95% | about 95% | about 95% |
| Messages written in the Python code | 49 | 93% | 93% | 93% |
| Recommendation data files (`data/*.json`, food tables) | 425 | 47% | 47% | 47% |

How to read the static count: the "not fully translated" items in the first row are the credits and people's names,
file names, the project title, the tech-stack list, the weekday/month names that the code translates when a page is built
(`date_label`), and sentences with `{placeholders}` that the script cannot match textually (they are translated and tested
at run time). In the third row, most of the remainder is **internal matching vocabulary that no user ever sees**: allergen
keywords (`akhrot`, `arachis`, `avena`), ingredient-label words, rule keys (`active_in_use`) and the USDA food
descriptions used only to look up nutrition values. Every sentence of recommendation text that *is* shown (skincare,
diet, exercise, face packs, lifestyle, safety warnings, the timetable and planner) is covered by the runtime audit.

### Dish names
Indian dish names are translated or transliterated where a natural form exists (Idli = இட்லி / इडली / ఇడ్లీ). Regional
alias names in brackets are shown in the local script as well.

### Intentionally not translated
- Brand and technology names (FaceSkin AI, OpenCV, MediaPipe, TensorFlow), file names and photo-credit names,
  the authors and the university name, the Lao et al. citation and the project title.
- Numbers, units of measure symbols and model names (ACNE04, F1).
- Skincare **ingredient names as printed on product labels** (INCI words such as *niacinamide*, *arachis*), in the
  "Allergy ingredients to look for on every label" list: the label is in English, so the English word is what the user
  must match. The sentence around it is translated.
- Text produced by the browser or the web server itself (for example the redirect notice of Werkzeug).

### Review status
All Tamil, Hindi and Telugu text was drafted by an AI model and checked only by machine (placeholder, script and shaping
checks). It has **not been reviewed by native speakers**; the wording of medical, safety and consent text in particular
needs human review before real use.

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
