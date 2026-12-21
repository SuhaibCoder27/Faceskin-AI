"""Measures what the skin masking changes, on real face photos you already have.

    python scripts/evaluate_skin_masks.py <folder of face photos> [--count 200] [--sheet contact.jpg]

Read-only on the photos. Writes only numbers to evaluation/opencv/skin_masks.json (no images, no file
names). The optional contact sheet is a picture of real people: save it OUTSIDE the project folder.

Two things are measured:

1. Coverage: for every photo, how much of each region survives masking, and how often a region is
   reported unavailable, grouped by skin tone (ITA angle from the person's own cheeks, nose and chin).
2. A controlled test of hair: a fringe of known hair colour is PAINTED over the top of the forehead of
   the same photo. The forehead measurement of the painted photo is compared with the unpainted photo,
   once with the old polygon-only mask and once with the new mask. A smaller change means the
   measurement is less affected by hair. Painted hair is a simulation, not real hair.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules import (face_detection, face_landmarks, face_regions, feature_extraction,  # noqa: E402
                     image_quality, skin_mask)

HAIR = {"black": (22, 18, 16), "dark_brown": (45, 35, 60), "blonde": (100, 160, 190),
        "red": (30, 60, 140), "grey": (170, 170, 170)}          # BGR
METRICS = ("brightness", "redness", "shine", "texture")
ITA_BANDS = [("very_light", 55, 1e9), ("light", 41, 55), ("intermediate", 28, 41),
             ("tan", 10, 28), ("brown", -30, 10), ("dark", -1e9, -30)]


def unique_photos(folder: Path, count: int, seed: int) -> list:
    """One file per source photo: the dataset has several altered copies of each."""
    groups = {}
    for path in sorted(folder.rglob("*")):
        if path.suffix.lower() in (".jpg", ".jpeg", ".png"):
            groups.setdefault(path.name.split(".rf.")[0], path)
    paths = list(groups.values())
    random.Random(seed).shuffle(paths)
    return paths[:count]


def prepare(path: Path):
    """The same steps as the app (align, crop, scale, landmarks, regions), without quality gates."""
    image = cv2.imread(str(path))
    if image is None:
        return None
    faces = face_detection.detect_faces(image)
    if len(faces) != 1:
        return None
    aligned = face_detection.align_face(image, faces[0])
    again = face_detection.detect_faces(aligned)
    box = again[0].box if again else faces[0].box
    crop, _, _ = face_detection.crop_face(aligned, box, margin=0.3)
    crop = cv2.resize(crop, (512, int(crop.shape[0] * 512 / crop.shape[1])))
    landmarks = face_landmarks.find_landmarks(crop)
    if landmarks is None:
        return None
    masks, _, failed = face_regions.extract_regions(crop, landmarks)
    return None if failed else (crop, landmarks, masks)


def ita_band(crop, landmarks, masks):
    lab = skin_mask._lab(crop)
    excluded = skin_mask.geometric_exclusion(crop.shape, landmarks)
    reference = skin_mask.skin_reference(lab, masks, excluded)
    if reference is None:
        return None, None
    lightness, _, blue_yellow = reference[0]
    ita = math.degrees(math.atan2(lightness - 50, blue_yellow if abs(blue_yellow) > 1e-3 else 1e-3))
    return next(name for name, low, high in ITA_BANDS if low <= ita < high), ita


def paint_fringe(crop, polygon_mask, colour, fraction, rng):
    """Cover the top part of the forehead polygon with noisy hair-coloured pixels."""
    rows = np.where(polygon_mask.any(axis=1))[0]
    cut = rows[0] + int(fraction * (rows[-1] - rows[0] + 1))
    area = polygon_mask.copy()
    area[cut:] = 0
    noise = rng.normal(0, 12, crop.shape).astype(np.float32)
    hair = np.clip(np.array(colour, np.float32) + noise, 0, 255).astype(np.uint8)
    hair = cv2.GaussianBlur(hair, (0, 0), 1.2)
    painted = crop.copy()
    painted[area > 0] = hair[area > 0]
    return painted


def forehead_values(image, masks):
    corrected = image_quality.correct_lighting(image)
    return feature_extraction.extract_features(image, masks, corrected)["forehead"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--sheet", type=Path)
    args = parser.parse_args()
    rng = np.random.default_rng(args.seed)

    coverage = {}                     # band -> region -> list of valid percent
    unavailable = {}                  # band -> region -> count
    photos = {}                       # band -> number of photos
    errors = {"old": {}, "new": {}}   # (colour, fraction) -> metric -> list of absolute change
    lost_forehead = {}                # (colour, fraction) -> times forehead became unavailable
    clean_loss = []                   # share of core-region polygon pixels removed on unpainted photos
    sheet_tiles, used, skipped = [], 0, 0

    for path in unique_photos(args.folder, args.count, args.seed):
        prepared = prepare(path)
        if prepared is None:
            skipped += 1
            continue
        crop, landmarks, masks = prepared
        band, _ = ita_band(crop, landmarks, masks)
        if band is None:
            skipped += 1
            continue
        used += 1
        photos[band] = photos.get(band, 0) + 1
        valid, report = skin_mask.refine(crop, landmarks, masks)
        for name, info in report.items():
            coverage.setdefault(band, {}).setdefault(name, []).append(info["valid_percent"])
            if not info["available"]:
                unavailable.setdefault(band, {}).setdefault(name, 0)
                unavailable[band][name] += 1
        for name in skin_mask.CORE_REGIONS:
            clean_loss.append(100 - report[name]["valid_percent"])
        if len(sheet_tiles) < 24:
            preview = skin_mask.measured_preview(crop, valid)
            sheet_tiles.append(cv2.resize(np.hstack([crop, preview]), (480, 300)))

        # Controlled hair test (only where the new method has a clean forehead to compare with).
        if "forehead" not in valid:
            continue
        old_clean = forehead_values(crop, masks)
        new_clean = forehead_values(crop, valid)
        for colour_name, colour in HAIR.items():
            for fraction in (0.3, 0.6):
                painted = paint_fringe(crop, masks["forehead"], colour, fraction, rng)
                key = f"{colour_name}@{int(fraction * 100)}%"
                for label, base, use in (("old", old_clean, masks), ("new", new_clean, None)):
                    if use is None:
                        now_valid, now_report = skin_mask.refine(painted, landmarks, masks)
                        if "forehead" not in now_valid:
                            lost_forehead[key] = lost_forehead.get(key, 0) + 1
                            continue
                        values = forehead_values(painted, now_valid)
                    else:
                        values = forehead_values(painted, use)
                    for metric in METRICS:
                        errors[label].setdefault(key, {}).setdefault(metric, []).append(abs(values[metric] - base[metric]))

    def summary(values):
        return {"median": round(float(np.median(values)), 2), "p90": round(float(np.percentile(values, 90)), 2),
                "n": len(values)} if values else None

    result = {
        "photos_used": used, "photos_skipped_no_single_face_or_landmarks": skipped, "photos_per_skin_tone_band": photos,
        "valid_skin_percent_median": {b: {r: round(float(np.median(v)), 1) for r, v in regions.items()}
                                      for b, regions in coverage.items()},
        "regions_reported_unavailable": unavailable,
        "core_region_pixels_removed_percent_on_unpainted_photos": summary(clean_loss),
        "painted_fringe_absolute_change": {
            label: {key: {m: summary(v) for m, v in metrics.items()} for key, metrics in table.items()}
            for label, table in errors.items()},
        "forehead_reported_unavailable_after_painting": lost_forehead,
        "note": "Painted hair is a simulation. Skin-tone bands use the ITA angle of each person's own skin. "
                "Photos come from a public Kaggle set with unverified labels and many young adults.",
    }
    out = ROOT / "evaluation" / "opencv" / "skin_masks.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    if args.sheet and sheet_tiles:
        rows = [np.hstack(sheet_tiles[i:i + 2]) for i in range(0, len(sheet_tiles) - 1, 2)]
        cv2.imwrite(str(args.sheet), np.vstack(rows))


if __name__ == "__main__":
    main()
