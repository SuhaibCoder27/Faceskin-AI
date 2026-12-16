"""Run the real analysis pipeline on controlled variations of ONE licensed portrait.

    python scripts/test_face_scenarios.py [--photo path] [--output evaluation/opencv]

Default photo: tests/fixtures/astronaut.png (NASA portrait, public domain). Variations are
made by software (blur, darkness, shapes drawn over the face, copies side by side). They are
a quick regression check of the rules, NOT a substitute for photos of real people with
glasses, masks, different skin tones, lighting and webcams. Skin-tone shifts here are colour
edits and say nothing about real skin tones. Thresholds are never changed by this script.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from modules import face_detection, pipeline  # noqa: E402


def upscale(img, factor):
    return cv2.resize(img, None, fx=factor, fy=factor, interpolation=cv2.INTER_LANCZOS4)


def face_box(img):
    faces = face_detection.detect_faces(img)
    return faces[0].box if faces else None


def scenarios(base):
    x, y, w, h = [int(v) for v in face_box(base)]
    out = {"baseline (upscaled so the face is large enough)": base}
    out["small face: whole picture reduced to 40%"] = cv2.resize(base, None, fx=0.4, fy=0.4, interpolation=cv2.INTER_AREA)
    canvas = np.full((base.shape[0] * 3, base.shape[1] * 3, 3), 128, np.uint8)
    canvas[base.shape[0]:2 * base.shape[0], base.shape[1]:2 * base.shape[1]] = base
    out["small face: portrait inside a large frame"] = canvas
    out["two faces side by side"] = np.hstack([base, base])
    for name, g in (("dark (gamma 1.8)", 1.8), ("very dark (gamma 3.5)", 3.5), ("bright (gamma 0.6)", 0.6)):
        t = (np.linspace(0, 1, 256) ** g * 255).astype(np.uint8)
        out[f"lighting: {name}"] = cv2.LUT(base, t)
    ramp = np.linspace(0.35, 1.0, base.shape[1])[None, :, None]
    out["lighting: strong side shadow"] = (base * ramp).astype(np.uint8)
    out["lighting: warm colour cast"] = np.clip(base * np.array([0.8, 1.0, 1.2]), 0, 255).astype(np.uint8)
    out["blur: mild"] = cv2.GaussianBlur(base, (0, 0), w / 60)
    out["blur: heavy"] = cv2.GaussianBlur(base, (0, 0), w / 15)
    cam = cv2.resize(base, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    cam = np.clip(cam + np.random.default_rng(1).normal(0, 6, cam.shape), 0, 255).astype(np.uint8)
    out["webcam-like: half resolution + noise"] = cv2.imdecode(cv2.imencode(".jpg", cam, [cv2.IMWRITE_JPEG_QUALITY, 60])[1], 1)
    g = base.copy()                                   # drawn "glasses": two dark ellipses over the eyes
    cv2.ellipse(g, (x + int(w * .3), y + int(h * .38)), (int(w * .17), int(h * .1)), 0, 0, 360, (20, 20, 20), -1)
    cv2.ellipse(g, (x + int(w * .7), y + int(h * .38)), (int(w * .17), int(h * .1)), 0, 0, 360, (20, 20, 20), -1)
    out["occlusion: dark drawn glasses over the eyes"] = g
    m = base.copy()                                   # drawn "mask" over nose and mouth
    cv2.rectangle(m, (x + int(w * .08), y + int(h * .5)), (x + int(w * .92), y + int(h * 1.0)), (200, 190, 150), -1)
    out["occlusion: drawn face mask over nose and mouth"] = m
    p = base.copy()
    cv2.rectangle(p, (x, y), (x + int(w * .45), y + int(h * .55)), (90, 70, 60), -1)
    out["occlusion: hand-sized patch over one cheek"] = p
    for name, gains in (("darker-skin-like colour edit (NOT real skin)", 0.55),):
        out[name] = np.clip(base.astype(np.float32) * np.array([0.6, 0.62, 0.7]) , 0, 255).astype(np.uint8)
    return out


def run(photo: Path, output: Path, relaxed: bool):
    """relaxed=True lowers the face-size and blur limits FOR THIS RUN ONLY (the test portrait's
    face is only ~90 px wide). It shows how the other checks behave; it is a diagnostic, and the
    app's real limits in config.py are untouched."""
    original = cv2.imread(str(photo))
    if relaxed:
        config.MIN_FACE_WIDTH, config.BLUR_THRESHOLD = 60, 5.0
    box = face_box(original)
    if box is None:
        raise SystemExit("No face in the base photo.")
    factor = 1.0 if relaxed else max(1.0, (config.MIN_FACE_WIDTH * 1.25) / box[2])
    base = upscale(original, factor) if factor != 1.0 else original
    rows = []
    for name, image in scenarios(base).items():
        faces = face_detection.detect_faces(image)
        try:
            result = pipeline.analyse(cv2.imencode(".png", image)[1].tobytes(), "scenario.png")
            outcome = {"accepted": True, "warnings": result["warnings"],
                       "acne_available": bool(result["acne"].get("available")),
                       "acne_withheld": bool(result["acne"].get("withheld"))}
        except pipeline.RetakeRequired as e:
            outcome = {"accepted": False, "reasons": e.reasons}
        rows.append({"scenario": name, "faces_detected": len(faces),
                     "face_width_px": int(faces[0].box[2]) if faces else None, **outcome})
        print(("ACCEPT " if outcome["accepted"] else "REJECT ") + name,
              "" if outcome["accepted"] else "-> " + " ".join(outcome["reasons"])[:110],
              "" if not outcome["accepted"] or not outcome["warnings"] else "| warnings: " + "; ".join(outcome["warnings"])[:90])
    output.mkdir(parents=True, exist_ok=True)
    (output / ("scenarios_relaxed_diagnostic.json" if relaxed else "scenarios_app_thresholds.json")).write_text(json.dumps(
        {"base_photo": photo.name, "relaxed_diagnostic": relaxed, "upscale_factor": round(factor, 2),
         "thresholds": {"MIN_FACE_WIDTH": config.MIN_FACE_WIDTH, "BLUR_THRESHOLD": config.BLUR_THRESHOLD,
                        "MAX_YAW_RATIO": config.MAX_YAW_RATIO},
         "scenarios": rows}, indent=2, default=str), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--photo", type=Path, default=ROOT / "tests" / "fixtures" / "astronaut.png")
    ap.add_argument("--output", type=Path, default=ROOT / "evaluation" / "opencv")
    ap.add_argument("--relaxed", action="store_true", help="diagnostic run with lower face-size/blur limits")
    a = ap.parse_args()
    run(a.photo, a.output, a.relaxed)
