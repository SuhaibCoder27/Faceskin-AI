"""Builds the downloadable PDF report with ReportLab (in memory)."""
import base64
import contextvars
import copy
import datetime
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, KeepTogether, ListFlowable, ListItem, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

import config
from modules import i18n
from modules.face_regions import LABELS
from modules.model_performance import acne_performance, skin_performance

# Same palette as the website (static/css/fs.css)
YELLOW = colors.HexColor("#facc15")        # yellow, black and white theme
BLACK = colors.HexColor("#141414")
SOFT = colors.HexColor("#fff9e5")
SAND = YELLOW
INK = BLACK
MUTED = colors.HexColor("#525252")
LINE = colors.HexColor("#e5e5e5")
SAGE = BLACK     # old name, kept so older imports still work
TEAL = BLACK   # kept so older imports still work

LIMITATIONS = [
    "Image measurements change with lighting, camera and make-up. They are not clinical tests.",
    "Model predictions can be wrong and may be less accurate for groups under-represented in training data.",
    "Individual acne spots are not detected.",
    "Recommendation rules are pending expert validation.",
    "Allergy filtering uses recipe ingredient lists; always check what you eat.",
]
DISCLAIMER = ("This report is for awareness and general wellness only. It is not a medical "
              "diagnosis or treatment plan and does not replace a dermatologist, doctor or dietitian.")

_styles = getSampleStyleSheet()
# Editorial serif for headings, clean sans for text (ReportLab built-in fonts, so nothing to embed or license).
TITLE = ParagraphStyle("fs_title", fontName="Times-Roman", fontSize=34, leading=38, textColor=colors.white, spaceAfter=4)
H2 = ParagraphStyle("fs_h2", fontName="Times-Roman", fontSize=18, leading=22, textColor=BLACK, spaceBefore=18, spaceAfter=7, keepWithNext=1)
H3 = ParagraphStyle("fs_h3", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=INK, spaceBefore=9, spaceAfter=3, keepWithNext=1)
BODY = ParagraphStyle("fs_body", fontName="Helvetica", fontSize=9.5, leading=14, textColor=INK, spaceAfter=4)
SMALL = ParagraphStyle("fs_small", parent=BODY, fontSize=8.5, leading=11.5, textColor=MUTED)
TH = ParagraphStyle("fs_th", parent=SMALL, fontName="Helvetica-Bold", textColor=INK)
COVER_SUB = ParagraphStyle("fs_cover_sub", parent=BODY, fontSize=11, leading=15, textColor=colors.HexColor("#e5e5e5"))
COVER_MINI = ParagraphStyle("fs_cover_mini", parent=BODY, fontSize=8, leading=11, textColor=colors.HexColor("#d4d4d4"))


# ---- language and fonts ----
# Tamil, Hindi and Telugu need fonts that contain their letters. Noto Sans (SIL Open Font Licence) is embedded, and
# shapable=True lets HarfBuzz join the letters correctly (conjuncts, vowel signs) instead of printing them one by one.
_lang = contextvars.ContextVar("report_lang", default="en")
FONT_NAMES = {"ta": "NotoSansTamil", "hi": "NotoSansDevanagari", "te": "NotoSansTelugu"}
_fonts_ready = set()


def register_fonts(lang: str) -> None:
    if lang not in FONT_NAMES or lang in _fonts_ready:
        return
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    name = FONT_NAMES[lang]
    for weight in ("Regular", "Bold"):
        path = config.BASE_DIR / "static" / "fonts" / "pdf" / f"{name}-{weight}.ttf"
        pdfmetrics.registerFont(TTFont(f"{name}-{weight}", str(path), shapable=True))
    _fonts_ready.add(lang)


def _font_for(lang: str, bold: bool) -> str:
    if lang not in FONT_NAMES:
        return "Helvetica-Bold" if bold else "Helvetica"
    return f"{FONT_NAMES[lang]}-{'Bold' if bold else 'Regular'}"


def _p(text, style=BODY) -> Paragraph:
    # escape() stops user text from being read as ReportLab markup
    lang = _lang.get()
    text = str(text)
    if lang != "en":
        text = i18n.translate_text(text, lang)
        style = copy.copy(style)
        style.fontName = _font_for(lang, "Bold" in style.fontName or (style.fontName == "Times-Roman" and style.fontSize > 15))
    return Paragraph(escape(text), style)


def _bullets(items) -> ListFlowable:
    return ListFlowable([ListItem(_p(i)) for i in items], bulletType="bullet", leftIndent=12)


def _numbered(items) -> ListFlowable:
    return ListFlowable([ListItem(_p(i)) for i in items], bulletType="1", leftIndent=14)


def _table(rows, widths) -> Table:
    table = Table([[_p(cell, TH if n == 0 else SMALL) for cell in row] for n, row in enumerate(rows)],
                  colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SOFT),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def _cover(today) -> Table:
    """A black banner with a yellow rule at the top of page one with the wordmark, tagline and date."""
    inner = [[_p("FaceSkin AI", TITLE)], [_p("Analyse Your Skin. Personalize Your Wellness.", COVER_SUB)],
             [Spacer(1, 6 * mm)], [_p(f"Your personal wellness report  |  {_date_text(today, _lang.get())}", COVER_MINI)],
             [_p("Awareness and general wellness only. Not a medical diagnosis.", COVER_MINI)]]
    banner = Table(inner, colWidths=[174 * mm])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BLACK), ("LEFTPADDING", (0, 0), (-1, -1), 9 * mm),
                                ("TOPPADDING", (0, 0), (0, 0), 9 * mm), ("BOTTOMPADDING", (0, -1), (-1, -1), 8 * mm),
                                ("TOPPADDING", (0, 1), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -2), 2),
                                ("LINEBELOW", (0, -1), (-1, -1), 4, SAND)]))
    return banner


def _prediction_text(result: dict) -> str:
    if not result.get("available"):
        return result.get("message", "Not available")
    label = result["label"].replace("_", " ").title()
    if result.get("uncertain"):
        return f"Uncertain (closest class {label}, confidence {result['confidence']}%)"
    return f"{label} (model confidence {result['confidence']}%)"


def _footer(canvas, document):
    canvas.saveState()
    canvas.setStrokeColor(YELLOW)
    canvas.setLineWidth(2.5)
    canvas.line(18 * mm, A4[1] - 10 * mm, A4[0] - 18 * mm, A4[1] - 10 * mm)
    canvas.setLineWidth(0.4)
    canvas.setStrokeColor(LINE)
    canvas.line(18 * mm, 15 * mm, A4[0] - 18 * mm, 15 * mm)
    lang = _lang.get()
    canvas.setFont(_font_for(lang, False), 8)
    canvas.setFillColor(MUTED)
    note = i18n.translate("awareness only, not a medical diagnosis", lang)
    page = i18n.translate("Page", lang)
    canvas.drawString(18 * mm, 10 * mm, f"FaceSkin AI  |  {note}")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"{page} {document.page}")
    canvas.restoreState()


def _wellness_sections(w, story):
    """Products, routines, face packs, timetable and weekly plan from modules.wellness."""
    r = w["routine"]
    story.append(_p("Your skincare products (what to look for)", H2))
    story.append(_p(f"Skin type: {r['skin_type']} ({r['skin_source']}). Acne: {r['acne'].replace('_', ' ')} "
                    f"({r['acne_source']}). {r['examples_note']}", SMALL))
    for p in r["products"]:
        story += [KeepTogether([_p(f"{p['name'].replace(' (optional)', '')} ({'essential' if p['kind'] == 'core' else 'optional'})", H3),
                  _bullets([f"Type: {p['formulation']}", "Look for: " + ", ".join(p["look_for"]),
                            "Avoid: " + ", ".join(p["avoid"]), "Why: " + p["why"], "How to apply: " + p["how"],
                            f"Order: {p['order']}. Time: {', '.join(p['when'])}. How often: {p['frequency']}"]
                           + ["Precaution: " + x for x in p["precautions"]] + ([p["note"]] if p["note"] else []))])]
    story += [_bullets(r["notes"] + r["skipped"] + r["avoid_combinations"])] if (r["notes"] or r["skipped"]) else []
    story.append(_p("Morning and night routine", H2))
    for title, steps, when in (("Morning", r["morning"], r["timing"]["morning"]),
                               ("Night", r["night"], r["timing"]["night"])):
        story += [KeepTogether([_p(f"{title} - {when}", H3),
                  _numbered(f"{x['step']}: {x['product']}. {x['how']}" for x in steps)])]
    story += [_p("Care tips and precautions", H3), _bullets(r["tips"] + r["precautions"] + r["hygiene"]),
              _p("Dermatologist: " + r["dermatologist"]),
              KeepTogether([_p("See a doctor if you notice:", H3), _bullets(r["see_doctor"])])]

    fp = w["packs"]
    story.append(_p("Optional homemade face packs", H2))
    if not fp["recommended"]:
        story.append(_p("No face pack is suggested. " + " ".join(fp["stops"]) if fp["stops"]
                        else "No face pack fits your answers safely. Face packs are never required."))
    else:
        story.append(_p(f"Optional. {fp['schedule']['pack']} on {' and '.join(fp['schedule']['days'])} is enough.", SMALL))
        lead = [story.pop(-2), story.pop(-1)]      # heading and intro stay with the first pack
        for pk in fp["packs"]:
            story += [KeepTogether(lead + [_p(pk["name"], H3), _bullets(
                ["Ingredients: " + "; ".join(f"{i['item']} ({i['quantity']})" for i in pk["ingredients"]),
                 "Preparation: " + pk["preparation"], "Apply: " + pk["application"],
                 f"Leave on: {pk['duration'].rstrip('.')}. How often: {pk['frequency']}. When: {pk['time']}",
                 "Do not use if: " + "; ".join(pk["do_not_use"])])])]
            lead = []
    story += [_p("Patch test: " + fp["patch_test"], SMALL),
              _p("Never use: " + ", ".join(fp["never_use"]) + ". Do not use a pack on broken, infected or very irritated skin. "
                 "Face packs do not cure any skin condition.", SMALL)]

    t = w["timetable"]
    story += [_p("Daily timetable", H2), _p(t["sleep_note"], SMALL)] + [_p(n, SMALL) for n in t.get("notes", [])]
    story += [
              _table([["Time", "Activity", "Details"]] + [[x["time"], x["title"], x["detail"]] for x in t["rows"]],
                     [20 * mm, 45 * mm, 109 * mm])]

    story.append(_p("Seven-day wellness planner", H2))
    story.append(_p("Every day: morning and night skincare as above, and the meals in the diet plan. "
                    "Tick items off on the website; this table shows exercise, face packs and wellness.", SMALL))
    rows = [["Day", "Exercise or rest", "Optional face pack", "Wellness"]]
    for d in w["weekly"]:
        kinds = {i["kind"]: i for i in d["items"]}
        move = kinds.get("Exercise") or kinds.get("Rest")
        rows.append([d["day"],
                     (move["label"] + (f" ({move['detail'].split('.')[0]})" if move["kind"] == "Exercise" else "")) if move else "-",
                     "Yes, if you choose" if "Optional" in kinds else "-",
                     kinds["Wellness"]["detail"]])
    story.append(_table(rows, [24 * mm, 56 * mm, 34 * mm, 60 * mm]))


def create_report(analysis, routine, diet_plan, exercise_plan, guidance,
                  bmi_result=None, include_photo=False, wellness=None, lang="en") -> io.BytesIO:
    lang = i18n.normalise(lang)
    register_fonts(lang)
    token = _lang.set(lang)
    try:
        return _build_report(analysis, routine, diet_plan, exercise_plan, guidance, bmi_result, include_photo,
                             wellness)
    finally:
        _lang.reset(token)


def _date_text(day, lang) -> str:
    return f"{day:%d %B %Y}" if lang == "en" else f"{day:%d-%m-%Y}"


def _finish(story) -> io.BytesIO:
    output = io.BytesIO()
    document = SimpleDocTemplate(output, pagesize=A4, title="FaceSkin AI Report",
                                 leftMargin=18 * mm, rightMargin=18 * mm,
                                 topMargin=16 * mm, bottomMargin=20 * mm)
    document.build(story, onFirstPage=_footer, onLaterPages=_footer)
    output.seek(0)
    return output


def create_saved_plan_report(plan, user) -> io.BytesIO:
    """PDF of a saved seven-day plan with its progress, in the user's language."""
    from modules import plans
    lang = i18n.normalise(user.language)
    register_fonts(lang)
    token = _lang.set(lang)
    try:
        prog = plans.progress(plan)
        day_word = i18n.translate("Day", lang)
        story = [_cover(datetime.date.today()),
                 _p(f"{_date_text(plan.start_date, lang)} - {_date_text(plan.end_date, lang)}  |  {plan.timezone}", SMALL),
                 Spacer(1, 2 * mm), _p("Your seven-day plan", H2),
                 _p(f"Skin type: {plan.skin_info['skin_type']}. Acne: {plan.skin_info['acne'].replace('_', ' ')}."),
                 _p("Morning skincare: " + ", ".join(plan.summary["morning"])),
                 _p("Night skincare: " + ", ".join(plan.summary["night"]))]
        rows = [["Day", "Done", "Pending"]]
        for d in prog["days"]:
            rows.append([f"{day_word} {d['n']} ({_date_text(d['date'], lang)})", d["done"], d["total"] - d["done"]])
        story += [_p("Progress", H2), _table(rows, [80 * mm, 40 * mm, 40 * mm]),
                  _p("These figures count the items ticked. They are not a medical score and do not measure your skin.", SMALL)]
        for d in prog["days"]:
            story.append(_p(f"{day_word} {d['n']}  -  {_date_text(d['date'], lang)}", H3))
            story.append(_table([["Item", "Details", "Status"]] + [
                [a.label, a.detail or "", "Done" if a.id in prog["done_ids"] else "Skipped" if a.id in prog["skipped_ids"]
                 else "Not suitable for me" if a.id in prog["unsuitable_ids"] else "Pending"] for a in d["activities"]],
                [40 * mm, 108 * mm, 26 * mm]))
        story += [_p("Model limitations", H2), _bullets(LIMITATIONS), _p("Medical disclaimer", H2), _p(DISCLAIMER)]
        return _finish(story)
    finally:
        _lang.reset(token)


def _build_report(analysis, routine, diet_plan, exercise_plan, guidance,
                  bmi_result=None, include_photo=False, wellness=None) -> io.BytesIO:
    lang = _lang.get()
    story = [
        _cover(datetime.date.today()),
        _p(f"Report date: {_date_text(datetime.date.today(), lang)}", SMALL),
        Spacer(1, 2 * mm),
    ]

    story.append(_p("Facial analysis", H2))
    if analysis:
        quality = analysis["quality"]
        story.append(_p(f"Image quality: passed. Sharpness {quality['sharpness']}, brightness "
                        f"{quality['brightness']} of 255."))
        story.append(_p("Skin type (model prediction): " + _prediction_text(analysis["skin_type"])))
        story.append(_p("Acne severity (model prediction): " + _prediction_text(analysis["acne"])))
        for result in (analysis["skin_type"], analysis["acne"]):
            story += [_p(note, SMALL) for note in result.get("notes", [])]
        spot = analysis["acne"].get("spot_check")
        if spot:
            story.append(_p(f"Experimental clear-skin check: {spot['spots']} acne-like spot(s) found "
                            f"(needs {spot['needed']}). Its thresholds are unvalidated.", SMALL))
        story += [_p(warning, SMALL) for warning in analysis.get("warnings", [])]
        if include_photo:
            data = base64.b64decode(analysis["image"].split(",", 1)[1])
            width = 50 * mm
            height = width * analysis["image_height"] / analysis["image_width"]
            story += [Spacer(1, 3 * mm), Image(io.BytesIO(data), width=width, height=height)]
        story.append(_p("Facial region measurements (measured values)", H3))
        rows = [["Region", "Redness (a*)", "Shine %", "Texture", "Roughness", "Brightness"]]
        for name, f in analysis["features"].items():
            rows.append([LABELS[name], f["redness"], f["shine"], f["texture"],
                         f["roughness"], f["brightness"]])
        for name, f in ((analysis.get("under_eye") or {}).get("features") or {}).items():
            rows.append([analysis["under_eye"]["labels"][name], f["redness"], f["shine"], f["texture"],
                         f["roughness"], f["brightness"]])
        story.append(_table(rows, [34 * mm] + [28 * mm] * 5))
        story.append(_p("These are pixel measurements, not findings, and they were not used to decide your skin type. "
                        "Hair, eyebrows, eyes, lips, teeth and background pixels were left out.", SMALL))
        for name, reason in (analysis.get("unavailable") or {}).items():
            label = LABELS.get(name) or ((analysis.get("under_eye") or {}).get("labels") or {}).get(name, name)
            story.append(_p(f"Not measured: {label}. {reason}", SMALL))
    else:
        story.append(_p("No facial photo was analysed in this session."))

    if wellness:
        _wellness_sections(wellness, story)
    else:
        story.append(_p("Skincare routine (general guidance)", H2))
        story.append(_p(f"Skin type: {routine['skin_type']} ({routine['skin_source']}). "
                        f"Acne: {routine['acne']} ({routine['acne_source']})."))
        for title, steps in (("Morning", routine["morning"]), ("Evening", routine["evening"])):
            story += [_p(title, H3), _bullets(f"{step}: {text}" for step, text in steps)]
        story += [_p("Care and precautions", H3),
                  _bullets(routine["tips"] + routine["sensitive_tips"] + routine["precautions"]),
                  _p("Dermatologist: " + routine["dermatologist"])]

    story.append(_p("Seven-day diet plan", H2))
    if diet_plan:
        rows = [["Day", "Breakfast", "Lunch", "Snack", "Dinner"]]
        for day in diet_plan["days"]:
            rows.append([day["day"]] + [
                ", ".join(f["name"] for f in day["meals"][meal]) or "No safe option"
                for meal in ("breakfast", "lunch", "snack", "dinner")])
        story.append(_table(rows, [22 * mm, 40 * mm, 46 * mm, 26 * mm, 40 * mm]))
        story += [_p(note, SMALL) for note in diet_plan["notes"] + [diet_plan["gl_note"]]]
        story.append(_bullets(diet_plan["hydration"]))
        if wellness and wellness.get("diet"):
            story.append(_p("What each meal is for", H3))
            story.append(_bullets(f"{n}: {benefit} Precaution: {caution}"
                                  for n, benefit, _, caution in wellness["diet"]["guidance"].values()))
            story.append(_p(wellness["diet"]["caveat"], SMALL))
    else:
        story.append(_p("Diet questions were not answered."))

    story.append(_p("Weekly exercise plan", H2))
    if exercise_plan:
        if exercise_plan["needs_clearance"]:
            story.append(_p("Get professional clearance before starting this plan."))
        rows = [["Day", "Activity", "Minutes", "How"]]
        rows += [[d["day"], d["name"], d["minutes"] or "-", d["how"]] for d in exercise_plan["week"]]
        story.append(_table(rows, [24 * mm, 38 * mm, 16 * mm, 96 * mm]))
        story += [_p(a, SMALL) for a in exercise_plan["limitation_advice"] + exercise_plan["notes"]]
        story.append(_p(exercise_plan["target"], SMALL))
        if wellness and wellness.get("exercise_details"):
            story.append(_bullets(f"{a['name']} ({a['minutes']} min, {a['difficulty']}): {a['benefit']} Safety: {a['safety']}"
                                  for a in wellness["exercise_details"]))
    else:
        story.append(_p("Fitness questions were not answered."))

    if bmi_result:
        story.append(_p("BMI", H2))
        category = bmi_result.get("category") or "adult categories do not apply"
        story.append(_p(f"BMI {bmi_result['bmi']} - {category}."))

    story.append(_p("Lifestyle guidance", H2))
    if guidance["personal"]:
        story.append(_bullets(guidance["personal"]))
    for section in guidance["sections"].values():
        # KeepTogether: ReportLab left a heading alone at the bottom of a page before a bullet list (seen on page 6).
        story.append(KeepTogether([_p(section["title"], H3), _bullets(section["tips"])]))

    story.append(_p("Technical notes", H2))
    if analysis:
        story.append(_p("The photo models are experimental and were not accurate enough to decide your plan, "
                        "so your own answers were used. Their measured accuracy:", SMALL))
        skin = skin_performance()
        if skin:
            story.append(_p("Skin type model accuracy: " + skin["summary"], SMALL))
        performance = acne_performance()
        if performance:
            story.append(_p("Acne model accuracy: " + performance["summary"], SMALL))
    story += [_p("Model limitations", H2), _bullets(LIMITATIONS),
              _p("Medical disclaimer", H2), _p(DISCLAIMER)]

    return _finish(story)
