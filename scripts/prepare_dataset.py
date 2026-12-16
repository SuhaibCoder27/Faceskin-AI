"""Check a dataset and write statistics without training anything.

    python scripts/prepare_dataset.py skin_type --data datasets/skin_type
    python scripts/prepare_dataset.py acne --data datasets/acne

Writes split.csv, dataset_stats.json and class_distribution.png into
evaluation/<task>/dataset/.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from training import common, dataset_tools  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Validate and describe a dataset")
    parser.add_argument("task", choices=["skin_type", "acne"])
    parser.add_argument("--data", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fold", type=int, default=0)
    args = parser.parse_args()
    data = args.data or config.DATASETS_DIR / args.task

    if args.task == "skin_type":
        samples, report = dataset_tools.scan_dataset(data, common.SKIN_CLASSES)
        classes, splits = common.SKIN_CLASSES, dataset_tools.split_by_subject(samples, args.seed)
    else:
        mapping = common.acne_mapping()
        classes = mapping["classes"]
        try:
            trainval, test, report = dataset_tools.scan_acne04(data, mapping["acne04_levels"], args.fold)
            train, val, _ = dataset_tools.split_by_subject(trainval, args.seed, (0.85, 0.15, 0))
            splits = (train, val, test)
        except FileNotFoundError:
            samples, report = dataset_tools.scan_dataset(data, classes, mapping["folders"])
            splits = dataset_tools.split_by_subject(samples, args.seed)
        found = {s[1] for part in splits for s in part}
        classes = [c for c in classes if c in found]

    if not any(splits):
        raise SystemExit(f"No labelled images found in {data}. Nothing was written.")
    output = common.EVALUATION_DIR / args.task / "dataset"
    stats = dataset_tools.write_report(output, dict(zip(("train", "validation", "test"), splits)),
                                       classes, report)
    print(json.dumps({"total": stats["total"], "checks": stats["checks"]}, indent=2))
    print("Saved to", output)


if __name__ == "__main__":
    main()
