"""Re-evaluate a trained model on its saved test split.

    python training/evaluate_models.py skin_type
    python training/evaluate_models.py acne --groups groups.csv

--groups is an optional CSV with columns  path,group  (for example the
lighting condition or skin tone of each test photo). Metrics are then also
reported for every group, to check whether the model is fair.
"""
import argparse
import csv
from pathlib import Path

from common import EVALUATION_DIR, config, evaluate, load_images, read_split

from modules.acne_classifier import acne_model
from modules.skin_classifier import skin_type_model

MODELS = {"skin_type": skin_type_model, "acne": acne_model}


def main():
    parser = argparse.ArgumentParser(description="Evaluate a trained model")
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("--groups", type=Path)
    args = parser.parse_args()
    wrapper = MODELS[args.model]
    wrapper.folder = config.MODELS_DIR / args.model
    if not wrapper.is_available():
        raise SystemExit(f"No trained model in {wrapper.folder}. Train it first; "
                         "there are no results yet.")
    model, metadata = wrapper.load()
    output = EVALUATION_DIR / args.model
    test = read_split(output)
    missing = [p for p, _, _ in test if not p.exists()]
    if missing:
        raise SystemExit(f"{len(missing)} test images are not on this computer, "
                         f"for example {missing[0]}. Run this where you trained.")

    def run(samples, name):
        images, labels, _ = load_images(samples, metadata["classes"], metadata["face_crop"])
        result = evaluate(model, images, labels, metadata["classes"], output, name,
                          metadata.get("temperature", 1.0))
        print(f"{name}: {result['images']} images, accuracy {result['accuracy']:.3f}, "
              f"macro F1 {result['macro_f1']:.3f}")

    run(test, "test")
    print((output / "test_report.txt").read_text(encoding="utf-8"))

    if args.groups:
        with open(args.groups, encoding="utf-8", newline="") as handle:
            groups = {Path(r["path"]).name: r["group"] for r in csv.DictReader(handle)}
        for group in sorted(set(groups.values())):
            members = [s for s in test if groups.get(s[0].name) == group]
            if members:
                run(members, "group_" + "".join(c for c in group if c.isalnum()))


if __name__ == "__main__":
    main()
