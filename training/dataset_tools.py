"""Checking, describing and splitting an image dataset (no TensorFlow needed).

A sample is a tuple (path, class_name, group_id). All pictures with the same
group_id stay in the same split: same person (if subjects.csv gives it) or
near-identical picture.
"""
import csv
import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
NEAR_DUPLICATE_BITS = 3      # picture fingerprints differing in <= 3 of 64 bits
SMALL_SIDE = 160             # pictures smaller than this are reported


# ------------------------------------------------------------ single images
def read_image(path: Path):
    """Return the decoded image, or None if the file is damaged."""
    data = np.frombuffer(Path(path).read_bytes(), np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None


def file_digest(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def difference_hash(image: np.ndarray) -> int:
    """64-bit fingerprint that stays similar after resizing or re-saving."""
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(grey, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


# ------------------------------------------------------------ whole dataset
def read_subjects(folder: Path) -> dict:
    """Optional subjects.csv with columns  file,subject  (file = class/name.jpg)."""
    path = folder / "subjects.csv"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8", newline="") as handle:
        return {row["file"]: row["subject"] for row in csv.DictReader(handle)}


def new_report() -> dict:
    return {"damaged": [], "duplicates": [], "conflicts": [], "ignored_folders": [],
            "small_images": [], "near_duplicate_groups": 0, "has_subject_ids": False}


def check_images(items: list, report: dict, subjects: dict = None) -> list:
    """items: (path, label, key). Removes bad files and groups related pictures."""
    subjects = subjects or {}
    seen, kept, conflicted = {}, [], set()
    for path, label, key in items:
        image = read_image(path)
        if image is None:
            report["damaged"].append(str(path))
            continue
        digest = file_digest(path)
        if digest in seen:
            if seen[digest] == label:
                report["duplicates"].append(str(path))
            else:        # same picture under two labels: one label is wrong
                conflicted.add(digest)
                report["conflicts"].append(str(path))
            continue
        seen[digest] = label
        if min(image.shape[:2]) < SMALL_SIDE:
            report["small_images"].append(str(path))
        kept.append((path, label, subjects.get(key), digest, difference_hash(image)))
    kept = [k for k in kept if k[3] not in conflicted]
    report["has_subject_ids"] = any(k[2] for k in kept)
    return group_related(kept, report)


def group_related(rows: list, report: dict) -> list:
    """Join pictures of the same subject, and near-duplicates, into one group."""
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    hashes = np.array([r[4] for r in rows], dtype=np.uint64)
    by_subject = {}
    for i, row in enumerate(rows):
        if row[2]:
            parent[find(i)] = find(by_subject.setdefault(row[2], i))
        if i:
            different = np.bitwise_xor(hashes[:i], hashes[i])
            bits = np.unpackbits(different.view(np.uint8).reshape(i, 8), axis=1).sum(axis=1)
            for j in np.flatnonzero(bits <= NEAR_DUPLICATE_BITS):
                parent[find(i)] = find(int(j))
    groups = Counter(find(i) for i in range(len(rows)))
    report["near_duplicate_groups"] = sum(1 for n in groups.values() if n > 1)
    return [(row[0], row[1], f"group{find(i)}") for i, row in enumerate(rows)]


def scan_dataset(folder: Path, classes: list, label_map: dict = None):
    """Read a folder with one sub-folder per class. Returns (samples, report)."""
    folder = Path(folder)
    label_map = label_map or {c: c for c in classes}
    report = new_report()
    items = []
    for directory in sorted(p for p in folder.iterdir() if p.is_dir()) if folder.exists() else []:
        label = label_map.get(directory.name.lower())
        if label not in classes:
            report["ignored_folders"].append(directory.name)
            continue
        items += [(p, label, f"{directory.name}/{p.name}")
                  for p in sorted(directory.rglob("*")) if p.suffix.lower() in IMAGE_TYPES]
    return check_images(items, report, read_subjects(folder)), report


# ------------------------------------------------------------ ACNE04 layout
def read_split_file(path: Path) -> list:
    """ACNE04 list file: one line per image, 'name level [lesion_count]'."""
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 2 and Path(parts[0]).suffix.lower() in IMAGE_TYPES:
            rows.append((parts[0], int(parts[1])))
    return rows


def find_acne04_lists(folder: Path, fold: int):
    """Return the official (trainval, test) list files of one fold, or None."""
    trainval = sorted(Path(folder).rglob(f"*trainval*_{fold}.txt"))
    test = sorted(p for p in Path(folder).rglob(f"*test*_{fold}.txt") if "trainval" not in p.name)
    return (trainval[0], test[0]) if trainval and test else None


def scan_acne04(folder: Path, levels: dict, fold: int = 0):
    """Use the official ACNE04 labels and train/test lists.

    levels maps the number in the list file to a class name.
    Returns (trainval_samples, test_samples, report).
    """
    lists = find_acne04_lists(folder, fold)
    if not lists:
        raise FileNotFoundError(f"No ACNE04 list files for fold {fold} under {folder}")
    images = {p.name: p for p in Path(folder).rglob("*") if p.suffix.lower() in IMAGE_TYPES}
    report = new_report()
    report["official_fold"] = fold
    report["missing_files"], report["name_label_mismatch"] = [], []

    items, test_names = [], set()
    for is_test, list_file in enumerate(lists):
        for name, level in read_split_file(list_file):
            if str(level) not in levels:
                raise ValueError(f"Unknown severity level {level} in {list_file.name}")
            if name not in images:
                report["missing_files"].append(name)
                continue
            named = re.match(r"lev(?:le|el)(\d)_", name)
            if named and int(named.group(1)) != level:
                report["name_label_mismatch"].append(name)
            items.append((images[name], levels[str(level)], name))
            if is_test:
                test_names.add(name)

    # Test images go first, so a duplicate is removed from training, not from test.
    items.sort(key=lambda item: item[2] not in test_names)
    samples = check_images(items, report, read_subjects(Path(folder)))
    test = [s for s in samples if s[0].name in test_names]
    test_groups = {s[2] for s in test}
    trainval = [s for s in samples if s[0].name not in test_names and s[2] not in test_groups]
    report["removed_from_training_as_near_test"] = len(samples) - len(test) - len(trainval)
    return trainval, test, report


# ------------------------------------------------------------ splitting
def split_by_subject(samples: list, seed: int, ratios=(0.70, 0.15, 0.15)):
    """Stratified train/validation/test split; one group stays in one split.

    A ratio of 0 for test returns an empty test list (used when the dataset
    already has an official test set).
    """
    groups = {}
    for sample in samples:
        groups.setdefault(sample[2], []).append(sample)
    by_class = {}
    for members in groups.values():
        majority = Counter(m[1] for m in members).most_common(1)[0][0]
        by_class.setdefault(majority, []).append(members)

    rng = random.Random(seed)
    splits = ([], [], [])
    for label in sorted(by_class):
        class_groups = by_class[label]
        rng.shuffle(class_groups)
        total = len(class_groups)
        n_val = max(1, round(total * ratios[1])) if ratios[1] else 0
        n_test = max(1, round(total * ratios[2])) if ratios[2] else 0
        for i, members in enumerate(class_groups):
            part = 2 if i < n_test else 1 if i < n_test + n_val else 0
            splits[part].extend(members)
    return splits


def statistics(samples: list, classes: list) -> dict:
    counts = Counter(s[1] for s in samples)
    present = [counts[c] for c in classes if counts[c]]
    ratio = round(max(present) / min(present), 2) if present else None
    return {
        "images": len(samples),
        "groups": len({s[2] for s in samples}),
        "per_class": {c: counts[c] for c in classes},
        "imbalance_ratio": ratio,
        "imbalanced": bool(ratio and ratio > 1.5),
        "missing_classes": [c for c in classes if not counts[c]],
    }


def write_report(folder: Path, splits: dict, classes: list, report: dict) -> dict:
    """Save manifest.csv, dataset_stats.json and a class distribution chart."""
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "split.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["split", "path", "class", "group"])
        for name, part in splits.items():
            writer.writerows([name, str(p), c, g] for p, c, g in part)
    everything = [s for part in splits.values() for s in part]
    stats = {
        "total": statistics(everything, classes),
        "splits": {name: statistics(part, classes) for name, part in splits.items()},
        "checks": {k: (len(v) if isinstance(v, list) else v) for k, v in report.items()},
        "examples": {k: v[:10] for k, v in report.items() if isinstance(v, list) and v},
    }
    (folder / "dataset_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figure, axis = plt.subplots(figsize=(7, 4))
    bottom = np.zeros(len(classes))
    for name, part in splits.items():
        values = [statistics(part, classes)["per_class"][c] for c in classes]
        axis.bar(classes, values, bottom=bottom, label=name)
        bottom += values
    axis.set_ylabel("images")
    axis.set_title("Class distribution")
    axis.legend()
    figure.tight_layout()
    figure.savefig(folder / "class_distribution.png", dpi=150)
    plt.close(figure)
    return stats
