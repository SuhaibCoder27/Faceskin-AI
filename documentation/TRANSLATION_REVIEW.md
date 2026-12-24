# Translations that need a native-speaker review

All Tamil, Hindi and Telugu text in this project is **machine-drafted and has not been reviewed by a native speaker.** The
in-app note says so. Nothing here should be called professionally translated.

Catalogue sources are `scripts/i18n_entries/part*.py` (English, Tamil, Hindi, Telugu); `python scripts/build_catalogues.py` builds
`data/i18n/{ta,hi,te}.json` (about 2,460 entries each). This change added:

| File | Entries | What | Review priority |
|---|---|---|---|
| `part15_food2.py` | 215 | names of the 203 foods added, plus 12 serving units. Everyday Indian dish words are in the local script (Idli = இட்லி); descriptive names are translated; bracketed alias names are dropped | High for compound dish names (for example Telugu and Tamil spellings of North-Indian dishes) |
| `part16_preferences.py` | 135 | food and exercise preference questions, exercise-plan details, "why" sentences, PDF section titles, weekly-feedback questions | High for the safety wording below |
| `part14_planner.py` | 120 | earlier: planner, marking items, weekly feedback | Medium |

Safety wording that matters most and should be read by a person who speaks the language:
* "Nothing unsafe was added to fill the gap..." (when too few safe foods exist);
* "Stop at once if you feel...", "Mild muscle tiredness is normal, but sharp pain is not...";
* "The plan never raises its own difficulty...", "This is not personal training or medical advice";
* "Only the result is saved, never the photo...", the model-limitation sentences in the PDF;
* the food-budget sentences ("These are not prices...").

Known weaknesses of this kind of translation: gendered and honorific forms in Hindi, Tamil sandhi and Telugu compound spelling
may read unnaturally, and transliterated dish names may differ from local spelling. Food names inside lists are translated one by one.

## What is checked automatically (not the same as correct)
`test_runtime_pages_have_no_untranslated_sentences_for_sample_users` renders the real pages for sample users and fails if a sentence
still contains English words after translation. This change extended it to the **account home, profile, saved-plan and review pages**.
`tests/test_final_refinement.py::test_pdf_text_is_fully_translated_in_each_language` does the same for the saved-plan PDF.
These prove a translation **exists**, not that it is good.
