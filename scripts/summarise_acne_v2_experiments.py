"""Re-compute the Acne V2 experiment table from the individual result files (validation only).

Reads evaluation/acne_v2/experiments/*.json (one per experiment and seed, exported from Colab),
recomputes mean and standard deviation (population SD, as the notebook did), compares them with
summary_validation.csv, checks each run changed only what its name says, and draws a chart.
Nothing is trained and no test photo is used.

Usage:  python scripts/summarise_acne_v2_experiments.py
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from training import acne_v2  # noqa: E402

FOLDER = ROOT / "evaluation" / "acne_v2" / "experiments"


def long(path: Path) -> Path:
    """Windows stops at 260 characters; this project path is long, so use the extended form."""
    return Path("\\\\?\\" + str(path)) if sys.platform == "win32" else path


KEYS = ["accuracy", "macro_f1", "quadratic_kappa", "severe_recall", "within_one_grade"]


def main():
    runs = [json.loads(long(p).read_text()) for p in sorted(FOLDER.glob("*__seed*.json"))]
    by = {}
    for r in runs:
        by.setdefault(r["experiment"], []).append(r)
    problems = []
    for name, rs in by.items():
        if r["split"] != "validation only" or any(x["split"] != "validation only" for x in rs):
            problems.append(f"{name}: not marked validation only")
        if sorted(x["seed"] for x in rs) != [7, 42, 123]:
            problems.append(f"{name}: seeds {[x['seed'] for x in rs]}")
        if any(x["settings"] != acne_v2.settings(name) for x in rs):
            problems.append(f"{name}: settings differ from training/acne_v2.py")
    table = {}
    for name, rs in by.items():
        row = {"seeds": sorted(x["seed"] for x in rs)}
        for k in KEYS:
            v = np.array([x["validation"][k] for x in rs])
            row[k] = {"mean": float(v.mean()), "sd": float(v.std()), "min": float(v.min()),
                      "max": float(v.max()), "per_seed": {x["seed"]: x["validation"][k] for x in rs}}
        table[name] = row
    # compare with the CSV the notebook wrote (rounded to 3 places)
    mismatches = []
    for line in csv.DictReader(open(FOLDER / "summary_validation.csv")):
        t = table[line["experiment"]]
        for k in KEYS:
            if abs(round(t[k]["mean"], 3) - float(line[k])) > 1e-9 or abs(round(t[k]["sd"], 3) - float(line[k + "_sd"])) > 1e-9:
                mismatches.append((line["experiment"], k, line[k], round(t[k]["mean"], 3)))
    # paired by seed: E6 minus E0 (same seed)
    paired = {}
    for k in KEYS:
        d = [by["E6_ordinal_severity"][i]["validation"][k] - e0["validation"][k]
             for i, e0 in enumerate(by["E0_baseline_V1_recipe"])
             if by["E6_ordinal_severity"][i]["seed"] == e0["seed"]]
        paired[k] = {"differences_by_seed": d, "mean": float(np.mean(d))}
    out = {"scope": "validation only (163 ACNE04 photos)", "problems": problems,
           "csv_mismatches": mismatches, "table": table, "e6_minus_e0_same_seed": paired}
    (ROOT / "evaluation" / "acne_v2" / "experiment_summary_verified.json").write_text(json.dumps(out, indent=2))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    names = ["E0_baseline_V1_recipe", "E3_regularised_dropout_labelsmooth", "E5_no_class_weights", "E6_ordinal_severity"]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for i, n in enumerate(names):
        t = table[n]["accuracy"]
        ax.bar(i, t["mean"] * 100, yerr=t["sd"] * 100, color="#2a7f62" if n.startswith("E6") else "#9aa5b1", capsize=4)
        ax.scatter([i] * 3, [v * 100 for v in t["per_seed"].values()], color="black", s=14, zorder=3)
        ax.text(i, 52, f"{t['mean']*100:.1f}%", ha="center", color="white", fontsize=10)
    ax.set_xticks(range(4), [n.split("_")[0] for n in names])
    ax.set_ylim(50, 75)
    ax.set_ylabel("Validation accuracy (%)")
    ax.set_title("Acne V2 experiments: validation accuracy, 3 seeds (dots), mean and SD\nValidation photos only, not a test result", fontsize=10)
    fig.tight_layout()
    fig.savefig(ROOT / "evaluation" / "acne_v2" / "validation_accuracy_chart.png", dpi=130)
    print(json.dumps({k: out[k] for k in ("problems", "csv_mismatches", "e6_minus_e0_same_seed")}, indent=1))
    for n in names:
        t = table[n]
        print(n, " | ".join(f"{k} {t[k]['mean']*100:.1f}±{t[k]['sd']*100:.1f}" if k != "quadratic_kappa"
                             else f"kappa {t[k]['mean']:.3f}±{t[k]['sd']:.3f}" for k in KEYS),
              "| severe per seed", {s: round(v, 3) for s, v in t["severe_recall"]["per_seed"].items()},
              "| acc per seed", {s: round(v, 3) for s, v in t["accuracy"]["per_seed"].items()})


if __name__ == "__main__":
    main()
