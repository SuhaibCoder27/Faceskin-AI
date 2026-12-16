"""Inspect and clean the Kaggle skin type download. The download itself is only read, never changed.

    python scripts/inspect_skin_type_dataset.py --data C:/path/to/unzipped/download
    python scripts/inspect_skin_type_dataset.py --data <download> --export C:/Users/<you>/skin_type
            --stage C:/Users/<you>/FaceSkin_Colab_Upload

Written to evaluation/skin_type/dataset/:
    inspection.json, dataset_report.md   counts, resolution, quality, faces, duplicates, leakage
    excluded_files.csv                   every file left out, with the reason
    samples_<class>.jpg, conflicts.jpg   pictures to look at yourself

--export writes the cleaned copy <export>/<class>/ and <export>.zip for Google Colab, splits it
70/15/15 exactly as the notebook will, and records the split counts. --stage copies the zip into
the upload folder. The labels are the uploader's and undocumented: experimental use only.
"""
import argparse
import csv
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from training import dataset_tools as dt  # noqa: E402

CLASSES = ("dry", "normal", "oily")
UPLOADER_SPLITS = {"train": "train", "training": "train", "test": "test", "testing": "test",
                   "valid": "valid", "val": "valid", "validation": "valid"}
SEED = 42                       # the same seed as the Colab notebook
# Roboflow exports name every altered version of one photo "<source>_jpg.rf.<version>.jpg"
CANDIDATE_SIMILARITY = 0.70     # which pairs get the keypoint check
MIN_KEYPOINTS = 25              # agreeing keypoints needed to call two files the same photo
ROBOFLOW = re.compile(r"(.+?)_(?:jpe?g|png|webp|bmp)\.rf\.", re.IGNORECASE)
PROVENANCE = {
    "name": "Oily, Dry and Normal Skin Types Dataset (Kaggle)",
    "uploader": "Shakya Dissanayake (shakyadissanayake)",
    "link": "https://www.kaggle.com/datasets/shakyadissanayake/oily-dry-and-normal-skin-types-dataset",
    "licence": "Apache 2.0, as claimed by the uploader; ownership of the photos is not documented",
    "not_documented": ["who assigned the labels and how", "where the photos came from",
                       "consent of the people shown", "skin tones, ages, cameras",
                       "subject identifiers"],
    "use": "Experimental only. The labels are not clinical ground truth.",
}


def classify_path(path: Path, root: Path):
    """(label, uploader_split) from folder names under the download root."""
    label = split = None
    for part in path.relative_to(root).parts[:-1]:
        low = part.lower()
        if low in CLASSES:
            label = low
        if low in UPLOADER_SPLITS:
            split = UPLOADER_SPLITS[low]
    return label, split


def read_checked(path: Path):
    """Decoded image, or None if the file is damaged or cut off."""
    try:
        with Image.open(path) as picture:
            picture.load()               # raises on truncated files that OpenCV would accept
    except Exception:
        return None
    return dt.read_image(path)


def measure(image: np.ndarray, face_check: bool) -> dict:
    h, w = image.shape[:2]
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(grey, (256, 256), interpolation=cv2.INTER_AREA)
    faces, face = None, None
    if face_check:
        from modules import face_detection
        try:
            found = face_detection.detect_faces(image)
        except face_detection.ModelMissingError:
            raise
        except Exception:
            found = []
        faces = len(found)
        face = bool(found) and found[0].box[2] * found[0].box[3] >= 0.05 * h * w
    return {"h": h, "w": w, "brightness": float(grey.mean()),
            "sharpness": float(cv2.Laplacian(small, cv2.CV_64F).var()),
            "face": face, "faces": faces}


def source_id(path: Path):
    """The photo a Roboflow file was made from, or None for other file names."""
    match = ROBOFLOW.match(path.name)
    return match.group(1) if match else None


def content_mask(image: np.ndarray) -> np.ndarray:
    """True where the picture is, False in the black padding the download added."""
    return cv2.medianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), 5) > 45


def trim(image: np.ndarray) -> np.ndarray:
    """Cut off the padding, so that fingerprints describe the photo and not the black bars."""
    mask = content_mask(image)
    rows, columns = np.flatnonzero(mask.any(axis=1)), np.flatnonzero(mask.any(axis=0))
    if len(rows) < 16 or len(columns) < 16:
        return image
    return image[rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1]


def uprightness(image: np.ndarray) -> float:
    """Share of the content's bounding box that is filled; rotated copies score lower."""
    mask = content_mask(image)
    rows, columns = np.flatnonzero(mask.any(axis=1)), np.flatnonzero(mask.any(axis=0))
    if not len(rows):
        return 0.0
    box = mask[rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1]
    return round(float(box.mean()), 3)


def embeddings(images: list) -> np.ndarray:
    """Unit vectors from the ImageNet MobileNetV2 (inference only, no training)."""
    from tensorflow import keras
    net = keras.applications.MobileNetV2(include_top=False, weights="imagenet", pooling="avg",
                                         input_shape=(224, 224, 3))
    batch = np.stack([cv2.resize(cv2.cvtColor(i, cv2.COLOR_BGR2RGB), (224, 224)) for i in images])
    out = net.predict(batch.astype(np.float32) / 127.5 - 1, batch_size=32, verbose=0)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def keypoint_matches(first, second) -> int:
    """Number of keypoints that agree on one rotation, scale and shift between two pictures."""
    (points_a, desc_a), (points_b, desc_b) = first, second
    if desc_a is None or desc_b is None or len(points_b) < 2:
        return 0
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(desc_a, desc_b, k=2)
    good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
    if len(good) < MIN_KEYPOINTS:
        return 0
    cv2.setRNGSeed(SEED)
    _, inliers = cv2.estimateAffinePartial2D(np.float32([points_a[m.queryIdx].pt for m in good]),
                                             np.float32([points_b[m.trainIdx].pt for m in good]))
    count = 0 if inliers is None else int(inliers.sum())
    return count if count >= MIN_KEYPOINTS and count >= 0.5 * len(good) else 0


def similar_pairs(records: list) -> list:
    """Resized, cropped, rotated or mirrored copies that the fingerprint misses."""
    best = {}
    for r in records:                      # one file per source photo is enough
        key = r["source"] or r["digest"]
        if key not in best or r["upright"] > best[key]["upright"]:
            best[key] = r
    chosen = list(best.values())
    if len(chosen) < 2:
        return []
    images = [trim(dt.read_image(r["path"])) for r in chosen]
    plain = embeddings(images)
    similarity = np.maximum(plain @ plain.T, plain @ embeddings([i[:, ::-1] for i in images]).T)
    orb = cv2.ORB_create(1000)

    def keypoints(image):
        scale = 480 / max(image.shape[:2])
        grey = cv2.cvtColor(cv2.resize(image, None, fx=scale, fy=scale), cv2.COLOR_BGR2GRAY)
        return orb.detectAndCompute(grey, None)
    normal = [keypoints(i) for i in images]
    mirrored = [keypoints(i[:, ::-1].copy()) for i in images]
    found = []
    for i, j in zip(*np.nonzero(np.triu(similarity >= CANDIDATE_SIMILARITY, 1))):
        if keypoint_matches(normal[i], normal[j]) or keypoint_matches(mirrored[i], normal[j]):
            found.append((chosen[i]["rel"], chosen[j]["rel"]))
    return found


def photo_groups(records: list, extra_pairs: list = ()) -> list:
    """Files that show the same photo: same source name, or identical, near-identical or mirrored."""
    parent = list(range(len(records)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    hashes = np.array([r["hash"] for r in records], dtype=np.uint64)
    first_of = {}
    for i, r in enumerate(records):
        for key in (("digest", r["digest"]), ("source", r["source"])):
            if key[1]:
                parent[find(i)] = find(first_of.setdefault(key, i))
        if i:
            same = distances(hashes[:i], hashes[i]) <= dt.NEAR_DUPLICATE_BITS
            mirrored = distances(hashes[:i], np.uint64(r["flipped"])) <= dt.NEAR_DUPLICATE_BITS
            for j in np.flatnonzero(same | mirrored):
                parent[find(i)] = find(int(j))
    position = {r["rel"]: i for i, r in enumerate(records)}
    for a, b in extra_pairs:
        parent[find(position[a])] = find(position[b])
    groups = defaultdict(list)
    for i, r in enumerate(records):
        groups[find(i)].append(r)
    return list(groups.values())


def find_groups(hashes: list) -> list:
    """Union-find over fingerprints: lists of indexes whose pictures are near-identical."""
    parent = list(range(len(hashes)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    values = np.array(hashes, dtype=np.uint64)
    for i in range(1, len(values)):
        for j in np.flatnonzero(distances(values[:i], values[i]) <= dt.NEAR_DUPLICATE_BITS):
            parent[find(i)] = find(int(j))
    groups = defaultdict(list)
    for i in range(len(values)):
        groups[find(i)].append(i)
    return list(groups.values())


def distances(hashes: np.ndarray, value) -> np.ndarray:
    diff = np.bitwise_xor(hashes, value)
    return np.unpackbits(diff.view(np.uint8).reshape(len(hashes), 8), axis=1).sum(axis=1)


def inspect(root: Path, face_check: bool = True, similarity: bool = False) -> dict:
    root = Path(root)
    files = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in dt.IMAGE_TYPES)
    report = {"folder": str(root), "provenance": PROVENANCE, "files_found": len(files),
              "unlabelled": [], "damaged": [], "small": []}
    records, excluded = [], []

    def exclude(rel, label, reason, related=""):
        excluded.append({"file": rel, "class": label or "", "reason": reason, "related_file": related})

    for path in files:
        rel = str(path.relative_to(root))
        label, split = classify_path(path, root)
        if label is None:
            report["unlabelled"].append(rel)
            exclude(rel, label, "no_class_folder")
            continue
        image = read_checked(path)
        if image is None:
            report["damaged"].append(rel)
            exclude(rel, label, "corrupted")
            continue
        record = {"path": path, "rel": rel, "label": label, "split": split,
                  "digest": dt.file_digest(path), "hash": dt.difference_hash(trim(image)),
                  "flipped": dt.difference_hash(cv2.flip(trim(image), 1)), "source": source_id(path),
                  "upright": uprightness(image), **measure(image, face_check)}
        if min(record["h"], record["w"]) < dt.SMALL_SIDE:
            report["small"].append(rel)          # reported, not removed
        records.append(record)

    # exact duplicates and conflicts
    by_digest = defaultdict(list)
    for r in records:
        by_digest[r["digest"]].append(r)
    exact_same, conflicts = [], []
    for group in by_digest.values():
        if len(group) > 1:
            (conflicts if len({g["label"] for g in group}) > 1 else exact_same).append(group)
    report["exact_duplicate_groups_same_label"] = len(exact_same)
    report["exact_duplicate_extra_files"] = sum(len(g) - 1 for g in exact_same)
    report["label_conflict_groups_exact"] = len(conflicts)
    report["label_conflict_examples"] = [[g["rel"] for g in grp][:4] for grp in conflicts[:10]]
    for group in exact_same:
        for extra in group[1:]:
            exclude(extra["rel"], extra["label"], "exact_duplicate", group[0]["rel"])
    for group in conflicts:
        for item in group:
            other = next(g for g in group if g["label"] != item["label"])
            exclude(item["rel"], item["label"], "exact_label_conflict", other["rel"])
    conflict_digests = {grp[0]["digest"] for grp in conflicts}

    # near duplicates among distinct files
    unique = [grp[0] for grp in by_digest.values()]
    near = [[unique[i] for i in g] for g in find_groups([u["hash"] for u in unique]) if len(g) > 1]
    near_cross_label = [g for g in near if len({x["label"] for x in g}) > 1]
    report["near_duplicate_groups"] = len(near)
    report["near_duplicate_images"] = sum(len(g) for g in near)
    report["near_duplicate_groups_with_different_labels"] = len(near_cross_label)
    report["near_duplicate_label_examples"] = [[x["rel"] for x in g][:4] for g in near_cross_label[:10]]
    report["uploader_split_leakage_groups"] = sum(
        1 for g in near if len({x["split"] for x in g if x["split"]}) > 1)
    report["exact_duplicates_across_uploader_splits"] = sum(
        1 for grp in by_digest.values() if len({g["split"] for g in grp if g["split"]}) > 1)
    report["uploader_splits_present"] = sorted({r["split"] for r in records if r["split"]})
    report["uploader_split_counts"] = {
        s: dict(Counter(r["label"] for r in records if r["split"] == s))
        for s in report["uploader_splits_present"]}

    removed = set(conflict_digests)
    for group in near_cross_label:
        for item in group:
            if item["digest"] not in removed:
                other = next(g for g in group if g["label"] != item["label"])
                exclude(item["rel"], item["label"], "near_duplicate_label_conflict", other["rel"])
                removed.add(item["digest"])

    # mirrored copies (a common augmentation that would otherwise cross the splits)
    mirrored = 0
    candidates = [u for u in unique if u["digest"] not in removed]
    hashes = np.array([u["hash"] for u in candidates], dtype=np.uint64)
    for i, item in enumerate(candidates):
        if i == 0 or item["digest"] in removed:
            continue
        same = distances(hashes[:i], hashes[i]) <= dt.NEAR_DUPLICATE_BITS
        flipped = distances(hashes[:i], np.uint64(item["flipped"])) <= dt.NEAR_DUPLICATE_BITS
        for j in np.flatnonzero(flipped & ~same):
            first = candidates[int(j)]
            if first["digest"] in removed:
                continue
            mirrored += 1
            if first["label"] == item["label"]:
                exclude(item["rel"], item["label"], "mirrored_duplicate", first["rel"])
            else:
                exclude(item["rel"], item["label"], "mirrored_label_conflict", first["rel"])
                exclude(first["rel"], first["label"], "mirrored_label_conflict", item["rel"])
                removed.add(first["digest"])
            removed.add(item["digest"])
            break
    report["mirrored_duplicate_pairs"] = mirrored

    # pre-made augmented copies: keep one file per source photo
    sources = {r["source"] for r in records if r["source"]}
    report["source_photos_by_file_name"] = len(sources)
    report["source_photos_in_several_uploader_splits"] = sum(
        len({r["split"] for r in records if r["source"] == s and r["split"]}) > 1 for s in sources)
    extra = similar_pairs(records) if similarity else []
    report["similar_photo_pairs"] = len(extra)
    if sources or extra:
        already = {e["file"] for e in excluded}
        tainted = {e["file"] for e in excluded if "conflict" in e["reason"]}
        paired = {rel for pair in extra for rel in pair}
        for group in photo_groups(records, extra):
            if not any(r["source"] or r["rel"] in paired for r in group):
                continue                   # ordinary files follow the rules above
            alive = [r for r in group if r["rel"] not in already]
            if len({r["label"] for r in group}) > 1 or any(r["rel"] in tainted for r in group):
                for r in alive:
                    other = next((g for g in group if g["label"] != r["label"]), group[0])
                    exclude(r["rel"], r["label"], "same_photo_label_conflict", other["rel"])
                removed.update(r["digest"] for r in group)
                continue
            if not alive:
                continue
            best = max(alive, key=lambda r: (r["upright"], r["face"] is True, r["sharpness"] * -1))
            for r in alive:
                if r is not best and r["digest"] != best["digest"]:
                    reason = ("augmented_copy" if r["source"] and r["source"] == best["source"]
                              else "resized_or_cropped_copy")
                    exclude(r["rel"], r["label"], reason, best["rel"])
            removed.update(r["digest"] for r in group if r["digest"] != best["digest"])
            unique = [best if u["digest"] == best["digest"] else u for u in unique]

    kept = [u for u in unique if u["digest"] not in removed]
    report["class_counts_raw"] = dict(Counter(r["label"] for r in records))
    report["class_counts_after_removing_exact_duplicates_and_conflicts"] = dict(
        Counter(u["label"] for u in unique if u["digest"] not in conflict_digests))
    counts_clean = Counter(u["label"] for u in kept)
    report["class_counts_cleaned"] = dict(counts_clean)
    report["images_cleaned"] = len(kept)
    report["excluded_by_reason"] = dict(Counter(e["reason"] for e in excluded))
    if counts_clean:
        report["imbalance_ratio"] = round(max(counts_clean.values()) / max(1, min(counts_clean.values())), 2)
    report["subject_identifiers"] = bool(dt.read_subjects(root))

    per = {}
    for c in CLASSES:
        rs = [r for r in records if r["label"] == c]
        if not rs:
            continue
        sides = [min(r["w"], r["h"]) for r in rs]
        per[c] = {
            "images": len(rs),
            "mean_width": round(float(np.mean([r["w"] for r in rs]))),
            "mean_height": round(float(np.mean([r["h"] for r in rs]))),
            "shortest_side_min_median_max": [min(sides), int(np.median(sides)), max(sides)],
            "mean_brightness_0_255": round(float(np.mean([r["brightness"] for r in rs])), 1),
            "blurred_share": round(float(np.mean([r["sharpness"] < config.BLUR_THRESHOLD for r in rs])), 3),
            "too_dark_share": round(float(np.mean([r["brightness"] < config.DARK_MEAN for r in rs])), 3),
            "too_bright_share": round(float(np.mean([r["brightness"] > config.BRIGHT_MEAN for r in rs])), 3),
            "face_found_share": (round(float(np.mean([bool(r["face"]) for r in rs])), 3)
                                 if face_check else None),
            "several_faces_share": (round(float(np.mean([r["faces"] > 1 for r in rs])), 3)
                                    if face_check else None),
            "sample_file_names": [r["rel"] for r in rs[:5]],
        }
    for c, values in per.items():
        ks = [r for r in kept if r["label"] == c]
        values["cleaned_face_found_share"] = (round(float(np.mean([bool(r["face"]) for r in ks])), 3)
                                              if face_check and ks else None)
    report["per_class_statistics"] = per

    report["warnings"] = []
    if report["source_photos_in_several_uploader_splits"] or sources:
        report["warnings"].append("The download holds several altered versions of the same photos; "
                                  "only one per photo is kept.")
    if (report["label_conflict_groups_exact"] or report["near_duplicate_groups_with_different_labels"]):
        report["warnings"].append("Same or near-identical pictures carry different labels: the labels are noisy.")
    if report["uploader_split_leakage_groups"] or report["exact_duplicates_across_uploader_splits"]:
        report["warnings"].append("The uploader's train/test/valid folders share pictures: do not use their split.")
    if per and face_check and min(v["face_found_share"] for v in per.values()) < 0.8:
        report["warnings"].append("Faces are not found in many pictures of some class: crops may be inconsistent.")
    brightness = [v["mean_brightness_0_255"] for v in per.values()]
    if brightness and max(brightness) - min(brightness) > 15:
        report["warnings"].append("Average brightness differs a lot between classes: a model may learn lighting, not skin.")
    if not report["subject_identifiers"]:
        report["warnings"].append("No subject identifiers: one person may appear in training and test, "
                                  "which can make test results look better than they are.")
    report["_records"], report["_kept"], report["_excluded"] = records, kept, excluded
    report["_near"] = near
    return report


# ------------------------------------------------------------ outputs
def contact_sheet(paths: list, titles: list, target: Path, columns: int = 6):
    """A grid of pictures with their file names, for looking at by eye."""
    cell, caption = 200, 18
    rows = -(-len(paths) // columns)
    sheet = np.full((rows * (cell + caption), columns * cell, 3), 255, np.uint8)
    for i, (path, title) in enumerate(zip(paths, titles)):
        image = dt.read_image(path)
        scale = cell / max(image.shape[:2])
        image = cv2.resize(image, (max(1, int(image.shape[1] * scale)), max(1, int(image.shape[0] * scale))),
                           interpolation=cv2.INTER_AREA)
        top, left = (i // columns) * (cell + caption), (i % columns) * cell
        sheet[top:top + image.shape[0], left:left + image.shape[1]] = image
        cv2.putText(sheet, title[-30:], (left + 2, top + cell + 13), cv2.FONT_HERSHEY_SIMPLEX,
                    0.35, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.imencode(".jpg", sheet)[1].tofile(str(target))


def write_outputs(report: dict, out: Path, samples_per_class: int = 24):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    public = {k: v for k, v in report.items() if not k.startswith("_")}
    public["folder"] = Path(report["folder"]).name    # no personal folder names in reports
    (out / "inspection.json").write_text(json.dumps(public, indent=2), encoding="utf-8")
    with open(out / "excluded_files.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, ["file", "class", "reason", "related_file"])
        writer.writeheader()
        writer.writerows(report["_excluded"])

    rng = np.random.default_rng(SEED)
    for c in CLASSES:
        rs = [r for r in report["_kept"] if r["label"] == c]
        if rs:
            pick = [rs[i] for i in rng.permutation(len(rs))[:samples_per_class]]
            contact_sheet([r["path"] for r in pick], [r["path"].name for r in pick],
                          out / f"samples_{c}.jpg")
    by_rel = {r["rel"]: r for r in report["_records"]}
    bad = [e for e in report["_excluded"] if "conflict" in e["reason"]][:48]
    if bad:
        contact_sheet([by_rel[e["file"]]["path"] for e in bad],
                      [f"{by_rel[e['file']]['path'].name[:22]} [{e['class']}]" for e in bad],
                      out / "conflicts.jpg")
    (out / "dataset_report.md").write_text(markdown_report(public), encoding="utf-8")


def markdown_report(r: dict) -> str:
    def table(title, rows):
        return [f"## {title}", "", "| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])] + [
            "| " + " | ".join(str(x) for x in row) + " |" for row in rows[1:]] + [""]

    lines = ["# Skin type dataset report", "", "Generated by scripts/inspect_skin_type_dataset.py. "
             "Labels are the uploader's and are not clinically verified.", ""]
    lines += table("Images per class", [["class", "readable files", "after cleaning"]] + [
        [c, r["class_counts_raw"].get(c, 0), r["class_counts_cleaned"].get(c, 0)] for c in CLASSES])
    if r["uploader_split_counts"]:
        lines += table("Uploader's own split (not used)", [["split", *CLASSES]] + [
            [s, *[v.get(c, 0) for c in CLASSES]] for s, v in r["uploader_split_counts"].items()])
    lines += table("Excluded files (details in excluded_files.csv)", [["reason", "files"]] + [
        [k, v] for k, v in r["excluded_by_reason"].items()] )
    keys = [k for k in next(iter(r["per_class_statistics"].values()), {}) if k != "sample_file_names"]
    if keys:
        lines += table("Resolution, quality and faces", [["measure", *r["per_class_statistics"]]] + [
            [k, *[v[k] for v in r["per_class_statistics"].values()]] for k in keys])
    if "split_counts" in r:
        lines += table("Cleaned split used for training", [["split", *CLASSES, "total"]] + [
            [s, *[v.get(c, 0) for c in CLASSES], sum(v.values())] for s, v in r["split_counts"].items()])
    lines += ["## Warnings", ""] + [f"- {w}" for w in r["warnings"]] + ["", "## Provenance", ""]
    lines += [f"- {k}: {', '.join(v) if isinstance(v, list) else v}" for k, v in r["provenance"].items()]
    return "\n".join(lines) + "\n"


def export(report: dict, target: Path, out: Path = None):
    """Write the cleaned copy, split it as the notebook will, and zip it."""
    target = Path(target).resolve()
    source = Path(report["folder"]).resolve()
    if target.exists():
        raise SystemExit(f"{target} already exists; choose a new folder.")
    if target.is_relative_to(source) or source.is_relative_to(target):
        raise SystemExit("The export folder must be completely separate from the download.")
    for c in CLASSES:
        (target / c).mkdir(parents=True)
    subjects = dt.read_subjects(source)
    new_subjects = []
    for i, u in enumerate(report["_kept"]):
        name = f"{u['label']}/{i:05d}{u['path'].suffix.lower()}"
        shutil.copy2(u["path"], target / name)
        subject = subjects.get(Path(u["rel"]).as_posix())
        if subject:
            new_subjects.append([name, subject])
    if new_subjects:
        with open(target / "subjects.csv", "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([["file", "subject"], *new_subjects])

    samples, checks = dt.scan_dataset(target, list(CLASSES))
    splits = dict(zip(("train", "validation", "test"), dt.split_by_subject(samples, SEED)))
    leaked = [(a, b) for a in splits for b in splits if a < b
              and ({s[2] for s in splits[a]} & {s[2] for s in splits[b]}
                   or {dt.file_digest(s[0]) for s in splits[a]} & {dt.file_digest(s[0]) for s in splits[b]})]
    if leaked:
        raise SystemExit(f"Leakage between splits {leaked}; nothing was zipped.")
    report["split_counts"] = {n: dict(Counter(s[1] for s in part)) for n, part in splits.items()}
    (target / "dataset_manifest.json").write_text(json.dumps(
        {"seed": SEED, "split_counts": report["split_counts"], "images": len(samples),
         "subject_identifiers": bool(new_subjects), "provenance": PROVENANCE}, indent=2), encoding="utf-8")
    if out:
        dt.write_report(Path(out), splits, list(CLASSES), checks)
        write_outputs(report, out)
    return shutil.make_archive(str(target), "zip", target.parent, target.name)


def main():
    ap = argparse.ArgumentParser(description="Inspect and clean the skin type dataset")
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--export", type=Path, help="new folder for the cleaned copy, e.g. .../skin_type")
    ap.add_argument("--stage", type=Path, help="folder to copy the zip into as skin_type.zip")
    ap.add_argument("--no-face-check", action="store_true")
    ap.add_argument("--no-similarity-check", action="store_true",
                    help="skip the search for resized or cropped copies (needs TensorFlow)")
    ap.add_argument("--out", type=Path, default=ROOT / "evaluation" / "skin_type" / "dataset")
    args = ap.parse_args()
    if args.stage and not args.export:
        ap.error("--stage needs --export")
    if not args.data.is_dir():
        raise SystemExit(f"Folder not found: {args.data}")
    report = inspect(args.data, not args.no_face_check, similarity=not args.no_similarity_check)
    if not report["class_counts_cleaned"]:
        raise SystemExit(f"No images in dry/normal/oily folders under {args.data}. Nothing was written.")
    write_outputs(report, args.out)
    print(json.dumps({k: v for k, v in report.items()
                      if not k.startswith("_") and k not in ("unlabelled", "damaged", "small")}, indent=2))
    print("Reports written to", args.out)
    if args.export:
        archive = Path(export(report, args.export, args.out))
        print("Split counts:", json.dumps(report["split_counts"]))
        print("Cleaned copy zipped to", archive)
        if args.stage:
            args.stage.mkdir(parents=True, exist_ok=True)
            shutil.copy(archive, args.stage / "skin_type.zip")
            print("Copied to", args.stage / "skin_type.zip")


if __name__ == "__main__":
    main()
