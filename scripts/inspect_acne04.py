"""Describe the real ACNE04 download: image sizes, label checks and a sample sheet.

    python scripts/inspect_acne04.py --data datasets/acne

Writes evaluation/acne/dataset/acne04_inspection.json and sample_images.jpg.
Nothing is invented: every number comes from the files on disk.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from training import common, dataset_tools  # noqa: E402

HAYASHI = [(5, "mild"), (20, "moderate"), (50, "severe"), (10 ** 9, "very_severe")]


def hayashi(count: int) -> str:
    return next(name for limit, name in HAYASHI if count <= limit)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("datasets/acne"))
    parser.add_argument("--output", type=Path, default=common.EVALUATION_DIR / "acne" / "dataset")
    args = parser.parse_args()
    levels = common.acne_mapping()["acne04_levels"]
    root = next(args.data.rglob("JPEGImages")).parent

    # Every list line of every fold: name, level, lesion count.
    rows = {}
    for list_file in sorted(root.glob("NNEW_*_*.txt")):
        for line in list_file.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 3:
                rows.setdefault(parts[0], set()).add((levels[parts[1]], int(parts[2])))
    images = {p.name: p for p in (root / "JPEGImages").glob("*.jpg")}

    sizes, per_class_sizes = [], {}
    agree = Counter()
    for name, entries in rows.items():
        label, count = sorted(entries)[0]
        agree["list_level_matches_lesion_count"] += hayashi(count) == label
        named = re.match(r"lev(?:le|el)(\d)_", name)
        agree["filename_prefix_matches_list_level"] += bool(named) and levels[named.group(1)] == label
        image = dataset_tools.read_image(images[name])
        sizes.append(image.shape[:2])
        per_class_sizes.setdefault(label, []).append(image.shape[:2])

    summary = {
        "images_on_disk": len(images), "images_in_lists": len(rows),
        "names_with_more_than_one_label_across_folds": sum(len(v) > 1 for v in rows.values()),
        "label_checks": dict(agree),
        "height_range": [int(min(s[0] for s in sizes)), int(max(s[0] for s in sizes))],
        "width_range": [int(min(s[1] for s in sizes)), int(max(s[1] for s in sizes))],
        "median_size_hw": [int(np.median([s[0] for s in sizes])), int(np.median([s[1] for s in sizes]))],
        "portrait_images": sum(h > w for h, w in sizes), "landscape_images": sum(w >= h for h, w in sizes),
        "lesion_count_range_per_class": {
            c: [min(n for e in rows.values() for l, n in e if l == c),
                max(n for e in rows.values() for l, n in e if l == c)] for c in levels.values()},
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "acne04_inspection.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Sample sheet: 6 random images per class, one row per class.
    rng = np.random.default_rng(0)
    sheet_rows = []
    for label in levels.values():
        names = sorted(n for n, e in rows.items() if sorted(e)[0][0] == label)
        picks = rng.choice(names, 6, replace=False)
        tiles = []
        for name in picks:
            tile = cv2.resize(dataset_tools.read_image(images[name]), (200, 200))
            cv2.putText(tile, label, (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            tiles.append(tile)
        sheet_rows.append(np.hstack(tiles))
    cv2.imwrite(str(args.output / "sample_images.jpg"), np.vstack(sheet_rows))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
