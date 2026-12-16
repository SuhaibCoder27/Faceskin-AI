"""Builds the downloadable PDF report with ReportLab (in memory)."""
import base64
import datetime
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, ListFlowable, ListItem, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

from modules.face_regions import LABELS
from modules.model_performance import acne_performance, skin_performance

TEAL = colors.HexColor("#0f766e")
SOFT = colors.HexColor("#e6f4f1")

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
TITLE = _styles["Title"]
H2 = _styles["Heading2"]
H2.textColor = TEAL
H3 = _styles["Heading3"]
BODY = _styles["BodyText"]
SMALL = _styles["BodyText"].clone("small", fontSize=8, leading=10)


def _p(text, style=BODY) -> Paragraph:
    # escape() stops user text from being read as ReportLab markup
    return Paragraph(escape(str(text)), style)


def _bullets(items) -> ListFlowable:
    return ListFlowable([ListItem(_p(i)) for i in items], bulletType="bullet", leftIndent=12)


def _table(rows, widths) -> Table:
    table = Table([[_p(cell, SMALL) for cell in row] for row in rows],
                  colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SOFT),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cfe0dc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return table


def _prediction_text(result: dict) -> str:
    if not result.get("available"):
        return result.get("message", "Not available")
    label = result["label"].replace("_", " ").title()
    if result.get("uncertain"):
        return f"Uncertain (closest class {label}, confidence {result['confidence']}%)"
    return f"{label} (model confidence {result['confidence']}%)"


def _footer(canvas, document):
    canvas.saveState()
    canvas.setFillColor(TEAL)
    canvas.rect(0, A4[1] - 8 * mm, A4[0], 8 * mm, stroke=0, fill=1)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(18 * mm, 10 * mm, "FaceSkin AI - awareness only, not a medical diagnosis")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {document.page}")
    canvas.restoreState()


def create_report(analysis, routine, diet_plan, exercise_plan, guidance,
                  bmi_result=None, include_photo=False) -> io.BytesIO:
    story = [
        _p("FaceSkin AI", TITLE),
        _p("Analyse Your Skin. Personalize Your Wellness."),
        _p(f"Report date: {datetime.date.today():%d %B %Y}"),
        Spacer(1, 4 * mm),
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
        skin = skin_performance()
        if skin and analysis["skin_type"].get("available"):
            story.append(_p("Skin type model accuracy: " + skin["summary"], SMALL))
        performance = acne_performance()
        if performance and analysis["acne"].get("available"):
            story.append(_p("Acne model accuracy: " + performance["summary"], SMALL))
        story += [_p(warning, SMALL) for warning in analysis.get("warnings", [])]
        if include_photo:
            data = base64.b64decode(analysis["image"].split(",", 1)[1])
            width = 65 * mm
            height = width * analysis["image_height"] / analysis["image_width"]
            story += [Spacer(1, 3 * mm), Image(io.BytesIO(data), width=width, height=height)]
        story.append(_p("Facial region measurements (measured values)", H3))
        rows = [["Region", "Redness (a*)", "Shine %", "Texture", "Roughness", "Brightness"]]
        for name, f in analysis["features"].items():
            rows.append([LABELS[name], f["redness"], f["shine"], f["texture"],
                         f["roughness"], f["brightness"]])
        story.append(_table(rows, [34 * mm] + [28 * mm] * 5))
    else:
        story.append(_p("No facial photo was analysed in this session."))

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
        story += [_p(section["title"], H3), _bullets(section["tips"])]

    story += [_p("Model limitations", H2), _bullets(LIMITATIONS),
              _p("Medical disclaimer", H2), _p(DISCLAIMER)]

    output = io.BytesIO()
    document = SimpleDocTemplate(output, pagesize=A4, title="FaceSkin AI Report",
                                 leftMargin=18 * mm, rightMargin=18 * mm,
                                 topMargin=16 * mm, bottomMargin=18 * mm)
    document.build(story, onFirstPage=_footer, onLaterPages=_footer)
    output.seek(0)
    return output
