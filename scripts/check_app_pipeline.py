"""Run the whole app pipeline (both models) on the skin type test photos.

For each photo: face detection, quality checks, regions, features, skin type and acne
predictions, then the skincare, diet, exercise and lifestyle rules; a PDF for the first few.
The photos are stock and web pictures from the training dataset's test split, not webcam or
phone photos of users. Acne has no true labels here, so it is only counted, never scored.

    python scripts/check_app_pipeline.py --data C:/Users/<you>/skin_type
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules import diet, exercise, lifestyle, pipeline, skincare  # noqa: E402
from modules.report_generator import create_report  # noqa: E402

PROFILE = {"age": 22, "diet_type": "vegetarian", "skin_type": "normal", "minutes": 30,
           "activity_level": "moderate", "experience": "beginner", "fitness_goal": "general"}
PDF_SAMPLES = 5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--evaluation", type=Path, default=ROOT / "evaluation" / "skin_type")
    args = ap.parse_args()
    with open(args.evaluation / "split.csv", encoding="utf-8", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r["split"] == "test"]

    rejected, acne_outcome, errors = Counter(), Counter(), []
    analysed = skin_right = skin_certain = pdfs = 0
    for row in rows:
        path = PurePosixPath(row["path"])
        file = args.data / path.parent.name / path.name
        try:
            analysis = pipeline.analyse(file.read_bytes(), file.name)
            routine = skincare.build_routine(analysis, PROFILE)
            # an unaccepted photo result must never drive the advice
            assert (routine["skin_type"], routine["skin_source"]) == ("normal", "self-reported")
            plans = (diet.build_plan(PROFILE, analysis), exercise.build_plan(PROFILE),
                     lifestyle.build_guidance(PROFILE))
            if pdfs < PDF_SAMPLES:
                pdf = create_report(analysis=analysis, routine=routine, diet_plan=plans[0],
                                    exercise_plan=plans[1], guidance=plans[2])
                assert pdf.getvalue().startswith(b"%PDF")
                pdfs += 1
        except pipeline.RetakeRequired as error:
            rejected[re.sub(r"\d+", "N", error.reasons[0]).split(":")[0].split(". ")[0]] += 1
            continue
        except Exception as error:                      # report, do not hide
            errors.append({"file": path.name, "error": f"{type(error).__name__}: {error}"})
            continue
        analysed += 1
        skin = analysis["skin_type"]
        skin_right += skin["label"] == row["class"]
        skin_certain += not skin["uncertain"]
        acne = analysis["acne"]
        acne_outcome["grade shown" if acne.get("available") else "grade withheld"] += 1

    result = {"scope": "automated run on dataset test photos; not a real-world or user test",
              "photos": len(rows), "analysed": analysed, "rejected_by_app_checks": dict(rejected),
              "errors": errors, "skin_matches_dataset_label": skin_right,
              "skin_accuracy_on_analysed": skin_right / analysed if analysed else None,
              "skin_shown_as_certain": skin_certain, "acne": dict(acne_outcome),
              "pdf_reports_built": pdfs}
    out = args.evaluation / "rescore"
    out.mkdir(parents=True, exist_ok=True)
    (out / "app_pipeline.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
