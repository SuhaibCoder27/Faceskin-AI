"""Audit the ACNE04 preparation: where every image went, and whether splits leak.

    python scripts/audit_acne04.py --data datasets/acne

Independent of the training code's own bookkeeping: file hashes are recomputed from the
bytes, and a second picture fingerprint is computed from a reduced-size decode.
Writes evaluation/acne/dataset/audit.json and excluded_images.csv.
"""
import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from training import common, dataset_tools  # noqa: E402


def fingerprint(path: Path) -> int:
    """64-bit difference hash from a 1/8-size greyscale decode (different from the pipeline's)."""
    data = np.frombuffer(path.read_bytes(), np.uint8)
    grey = cv2.imdecode(data, cv2.IMREAD_REDUCED_GRAYSCALE_8)
    small = cv2.resize(grey, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("datasets/acne"))
    parser.add_argument("--fold", type=int, default=0)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    out = common.EVALUATION_DIR / "acne" / "dataset"
    levels = common.acne_mapping()["acne04_levels"]

    # --- raw official lists for this fold
    lists = dataset_tools.find_acne04_lists(args.data, args.fold)
    official = {}
    for is_test, list_file in enumerate(lists):
        for name, level in dataset_tools.read_split_file(list_file):
            official[name] = ("test" if is_test else "trainval", levels[str(level)])
    paths = {p.name: p for p in args.data.rglob("*.jpg")}
    raw_total = len(official)

    # --- what the project's pipeline keeps
    trainval, test, report = dataset_tools.scan_acne04(args.data, levels, args.fold)
    train, val, _ = dataset_tools.split_by_subject(trainval, args.seed, (0.85, 0.15, 0))
    splits = {"train": train, "validation": val, "test": test}
    kept = {s[0].name: (part, s[2]) for part, members in splits.items() for s in members}

    # --- independent recomputation from the bytes
    digest = {n: hashlib.sha256(paths[n].read_bytes()).hexdigest() for n in official}
    by_digest = defaultdict(list)
    for name, d in digest.items():
        by_digest[d].append(name)
    finger = {n: fingerprint(paths[n]) for n in official}

    reasons, rows = Counter(), []
    for name in sorted(official):
        if name in kept:
            continue
        split, label = official[name]
        twins = [t for t in by_digest[digest[name]] if t != name]
        twin_labels = {official[t][1] for t in twins}
        if twins and (label not in twin_labels or len(twin_labels) > 1):
            reason = "same picture listed under different grades (all copies dropped)"
        elif twins:
            reason = "exact duplicate (another copy kept)"
        else:
            reason = "near-identical to a test image (removed from training)"
            close = [t for t in kept if kept[t][0] == "test" and hamming(finger[name], finger[t]) <= 6]
            if not close:
                reason += " [!! no close test image found by the second fingerprint]"
        reasons[reason] += 1
        rows.append([name, split, label, reason, ";".join(twins)])
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "excluded_images.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["file", "official_split", "grade", "reason", "identical_to"])
        writer.writerows(rows)

    # --- leakage checks on the final splits
    names = {part: {s[0].name for s in members} for part, members in splits.items()}
    groups = {part: {s[2] for s in members} for part, members in splits.items()}
    digests = {part: {digest[n] for n in names[part]} for part in splits}
    pairs = [("train", "validation"), ("train", "test"), ("validation", "test")]
    leak = {
        "file_name_overlap": {f"{a}/{b}": len(names[a] & names[b]) for a, b in pairs},
        "identical_bytes_overlap": {f"{a}/{b}": len(digests[a] & digests[b]) for a, b in pairs},
        "pipeline_group_overlap": {f"{a}/{b}": len(groups[a] & groups[b]) for a, b in pairs},
    }
    distances = {}
    for a, b in pairs:
        d = np.array([[hamming(finger[x], finger[y]) for y in names[b]] for x in names[a]])
        distances[f"{a}/{b}"] = {"closest_pair_bits": int(d.min()),
                                 "pairs_within_3_bits": int((d <= 3).sum()),
                                 "pairs_within_6_bits": int((d <= 6).sum())}
    leak["second_fingerprint_distances"] = distances
    removed_names = {r[0] for r in rows}
    leak["excluded_images_present_in_any_split"] = len(removed_names & set(kept))
    leak["conflicting_grade_images_present_in_any_split"] = sum(
        1 for r in rows if r[3].startswith("same picture") and r[0] in kept)
    leak["train_files_all_from_official_trainval"] = all(official[n][0] == "trainval" for n in names["train"] | names["validation"])
    leak["test_files_all_from_official_test"] = all(official[n][0] == "test" for n in names["test"])

    y_train = [s[1] for s in train]
    counts = Counter(y_train)
    total = len(y_train)
    classes = [c for c in common.acne_mapping()["classes"] if c in counts]
    weights = {c: round(total / (len(classes) * counts[c]), 3) for c in classes}

    audit = {
        "raw_images_in_official_lists": raw_total,
        "raw_by_official_split": dict(Counter(v[0] for v in official.values())),
        "excluded_total": len(rows), "excluded_by_reason": dict(reasons),
        "final_total": len(kept), "reconciles": raw_total - len(rows) == len(kept),
        "final_by_split": {p: len(n) for p, n in names.items()},
        "leakage": leak,
        "class_weights_from_training_images_only": {"train_counts": dict(counts), "weights": weights},
    }
    (out / "audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
