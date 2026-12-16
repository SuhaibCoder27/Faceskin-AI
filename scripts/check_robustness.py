"""Measure how the quality checks and features react to lighting and blur.

    python scripts/check_robustness.py --photos path/to/folder

Each photo is analysed as it is and after artificial changes. Use photos of
people who agreed, covering different skin tones; an optional groups.csv
(columns: file,group) in the folder adds per-group results. Photos are not
copied or saved. Artificial changes are not the same as real lighting.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from modules import image_quality, pipeline  # noqa: E402

METRICS = ["redness", "shine", "texture", "roughness", "brightness", "lbp_uniformity"]


def gamma(image, value):
    table = (np.linspace(0, 1, 256) ** value * 255).astype(np.uint8)
    return cv2.LUT(image, table)


def side_shadow(image):
    ramp = np.linspace(0.45, 1.0, image.shape[1])[None, :, None]
    return (image * ramp).astype(np.uint8)


CHANGES = {
    "original": lambda i: i,
    "darker": lambda i: gamma(i, 1.8),
    "very_dark": lambda i: gamma(i, 3.5),
    "brighter": lambda i: gamma(i, 0.6),
    "very_bright": lambda i: cv2.convertScaleAbs(i, alpha=1.7, beta=60),
    "warm_light": lambda i: np.clip(i * np.array([0.8, 1.0, 1.15]), 0, 255).astype(np.uint8),
    "side_shadow": side_shadow,
    "blurred": lambda i: cv2.GaussianBlur(i, (0, 0), max(2.0, i.shape[1] / 150)),
}


def measure(image):
    try:
        result = pipeline.analyse(cv2.imencode(".png", image)[1].tobytes(), "photo.png")
    except pipeline.RetakeRequired as error:
        return {"accepted": False, "reasons": error.reasons}
    means = {m: float(np.mean([r[m] for r in result["features"].values()])) for m in METRICS}
    return {"accepted": True, "warnings": len(result["warnings"]), "features": means}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--photos", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=config.BASE_DIR / "evaluation" / "opencv")
    args = parser.parse_args()
    photos = sorted(p for p in args.photos.iterdir()
                    if p.suffix.lower().lstrip(".") in config.ALLOWED_EXTENSIONS)
    if not photos:
        raise SystemExit("No photos found.")
    groups = {}
    if (args.photos / "groups.csv").exists():
        with open(args.photos / "groups.csv", encoding="utf-8-sig", newline="") as handle:
            groups = {r["file"]: r["group"] for r in csv.DictReader(handle)}

    rows = []
    for number, path in enumerate(photos, 1):
        image = cv2.imread(str(path))
        if image is None:
            print("cannot read", path.name)
            continue
        base = measure(image)
        for change, function in CHANGES.items():
            result = base if change == "original" else measure(function(image))
            row = {"photo": number, "group": groups.get(path.name, ""), "change": change,
                   "accepted": result["accepted"], "warnings": result.get("warnings", ""),
                   "reason": " ".join(result.get("reasons", [])),
                   "sharpness": round(image_quality.blur_score(function(image)), 1)}
            for metric in METRICS:
                both = base["accepted"] and result["accepted"]
                row["change_in_" + metric] = (round(result["features"][metric]
                                                    - base["features"][metric], 2) if both else "")
            rows.append(row)

    args.output.mkdir(parents=True, exist_ok=True)
    with open(args.output / "robustness.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = {}
    for row in rows:
        key = row["change"] if not row["group"] else f"{row['group']} / {row['change']}"
        total = summary.setdefault(key, {"photos": 0, "accepted": 0})
        total["photos"] += 1
        total["accepted"] += int(row["accepted"])
    (args.output / "robustness_summary.json").write_text(json.dumps(summary, indent=2),
                                                         encoding="utf-8")
    for row in rows:
        print(f"photo {row['photo']:>3} {row['change']:<12} "
              f"{'accepted' if row['accepted'] else 'retake: ' + row['reason']}")
    print("Saved to", args.output)


if __name__ == "__main__":
    main()
