# Multilingual PDF report: page review

`{en,ta,hi,te}_sheetN.png` are contact sheets of every page (4 pages per sheet) of the full report (with photo, all
sections) for one test person: English 8 pages, Tamil 10, Hindi 7, Telugu 8. Eleven further reports (other test people,
with and without photo, plan report) were generated per language and text-checked.

Checked: Noto Sans Tamil / Devanagari / Telugu embedded; letters join and vowel signs sit correctly (HarfBuzz shaping);
no missing-character boxes; text wraps inside tables and does not overlap; page breaks keep headings with their content;
footer and page numbers are translated. Text extraction of the generated PDFs shows no English words except the
brand name, dataset name (ACNE04), "macro F1" and the English allergen words printed on product labels.
Known cosmetic point: a narrow Tamil table heading ("shininess") wraps onto two lines. Dates in non-English PDFs are
shown as DD-MM-YYYY digits.
