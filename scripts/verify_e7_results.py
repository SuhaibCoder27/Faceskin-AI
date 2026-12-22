"""Verify the E7 Colab results (validation only) and apply the decision rule that was fixed BEFORE the run.

Reads evaluation/acne_e7/runs/*.json (E0, E6, E7 x seeds 7, 42, 123), checks they are real full-length GPU-style runs on the
same split, recomputes every metric from the saved validation probabilities, applies the rule, draws charts.
Nothing is trained; the ACNE04 test photos are never opened.

Usage:  python scripts/verify_e7_results.py
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from training import acne_v2  # noqa: E402

RUNS = ROOT / "evaluation" / "acne_e7" / "runs"
OUT = ROOT / "evaluation" / "acne_e7"
NAMES = ["E0_baseline_V1_recipe", "E6_ordinal_severity", "E7_weighted_ordinal_severity"]
SEEDS = [7, 42, 123]
CLASSES = acne_v2.CLASSES


def long(path: Path) -> Path:
    return Path("\\\\?\\" + str(path)) if sys.platform == "win32" else path


def main():
    runs = {(r["experiment"], r["seed"]): r for r in
            (json.loads(long(p).read_text(encoding="utf-8")) for p in sorted(RUNS.glob("*__seed*.json")))}
    checks, problems = {}, []
    checks["all_nine_runs_present"] = all((n, s) in runs for n in NAMES for s in SEEDS) and len(runs) == 9
    checks["only_validation_marked"] = all(r["split"] == "validation only" for r in runs.values())
    checks["settings_equal_code"] = all(r["settings"] == acne_v2.settings(r["experiment"]) for r in runs.values())
    checks["full_length_epoch_settings"] = all((r["settings"]["head_epochs"], r["settings"]["finetune_epochs"]) == (15, 15) for r in runs.values())
    checks["no_local_test_seed"] = all(s in SEEDS for _, s in runs)
    checks["weighting_applied"] = {n: sorted({runs[(n, s)]["weighting_applied"] for s in SEEDS}) for n in NAMES}
    checks["e7_weighted_e6_not"] = (checks["weighting_applied"][NAMES[2]] == ["ordinal_sample_weights"]
                                    and checks["weighting_applied"][NAMES[1]] == ["none"]
                                    and checks["weighting_applied"][NAMES[0]] == ["class_weight"])

    # validation labels from the split file written when the earlier experiments ran (same order as the notebook)
    rows = [r for r in csv.DictReader(open(ROOT / "evaluation" / "acne" / "split.csv", encoding="utf-8")) if r["split"] == "validation"]
    truth = np.array([CLASSES.index(r["class"]) for r in rows])
    checks["validation_photos"] = int(len(truth))
    checks["validation_class_counts"] = {c: int((truth == i).sum()) for i, c in enumerate(CLASSES)}
    # a different split would not reproduce the recorded accuracy / confusion matrix from the saved probabilities
    mismatch = []
    for key, r in runs.items():
        probs = np.array(r["validation_probabilities"])
        pred = probs.argmax(1)
        again = acne_v2.validation_metrics(probs, truth)
        for k, v in r["validation"].items():
            if abs(again[k] - v) > 1e-9:
                mismatch.append((key, k, v, again[k]))
        if acne_v2.detailed_metrics(probs, truth)["confusion_matrix"] != r["detailed"]["confusion_matrix"]:
            mismatch.append((key, "confusion_matrix"))
        if probs.shape != (163, 4) or abs(probs.sum(1) - 1).max() > 1e-3:
            mismatch.append((key, "probabilities"))
    checks["recomputed_metrics_mismatches"] = mismatch
    checks["same_split_as_earlier_experiments"] = not mismatch and checks["validation_class_counts"] == {"mild": 57, "moderate": 70, "severe": 20, "very_severe": 16}

    # earlier (v2 experiments) records for the same seeds, to see GPU run-to-run drift
    old = {}
    for p in (ROOT / "evaluation" / "acne_v2" / "experiments").glob("*__seed*.json"):
        r = json.loads(long(p).read_text(encoding="utf-8"))
        old[(r["experiment"], r["seed"])] = r["validation"]
    drift = {}
    for n in NAMES[:2]:
        drift[n] = {s: {k: round(runs[(n, s)]["validation"][k] - old[(n, s)][k], 4) for k in ("accuracy", "severe_recall", "quadratic_kappa")} for s in SEEDS}
    checks["difference_from_earlier_run_of_same_experiment_and_seed"] = drift

    def per(n, getter):
        v = np.array([getter(runs[(n, s)]) for s in SEEDS], dtype=float)
        return float(v.mean()), float(v.std()), v
    metrics = {
        "accuracy": lambda r: r["validation"]["accuracy"], "macro_precision": lambda r: r["detailed"]["macro_precision"],
        "macro_recall": lambda r: r["detailed"]["macro_recall"], "macro_f1": lambda r: r["detailed"]["macro_f1"],
        "quadratic_kappa": lambda r: r["validation"]["quadratic_kappa"],
        "mild_recall": lambda r: r["detailed"]["per_class_recall"]["mild"], "moderate_recall": lambda r: r["detailed"]["per_class_recall"]["moderate"],
        "severe_recall": lambda r: r["detailed"]["severe_recall"], "very_severe_recall": lambda r: r["detailed"]["very_severe_recall"],
        "severe_or_above_recall": lambda r: r["detailed"]["severe_or_above_recall"],
        "within_one_grade": lambda r: r["validation"]["within_one_grade"],
        "undergrading_rate": lambda r: r["detailed"]["undergrading_rate"], "overgrading_rate": lambda r: r["detailed"]["overgrading_rate"],
        "overgraded_by_2_or_more": lambda r: r["detailed"]["overgraded_by_2_or_more"],
        "undergraded_by_2_or_more": lambda r: r["detailed"]["undergraded_by_2_or_more"],
        "ece": lambda r: r["detailed"]["ece"], "nll": lambda r: r["detailed"]["nll"], "brier": lambda r: r["detailed"]["brier"],
        "share_confident_0_6": lambda r: r["detailed"]["share_confident_0_6"],
        "accuracy_when_confident": lambda r: r["detailed"]["accuracy_when_confident"],
    }
    table = {n: {m: dict(zip(("mean", "sd"), per(n, g)[:2])) | {"per_seed": dict(zip(SEEDS, map(float, per(n, g)[2])))}
                 for m, g in metrics.items()} for n in NAMES}
    cm = {n: np.sum([runs[(n, s)]["detailed"]["confusion_matrix"] for s in SEEDS], axis=0).tolist() for n in NAMES}

    e0, e6, e7 = (table[n] for n in NAMES)
    rule = {
        "1_severe_recall_higher_than_E6": (e7["severe_recall"]["mean"], ">", e6["severe_recall"]["mean"],
                                           e7["severe_recall"]["mean"] > e6["severe_recall"]["mean"]),
        "2_macro_recall_higher_than_E6": (e7["macro_recall"]["mean"], ">", e6["macro_recall"]["mean"],
                                          e7["macro_recall"]["mean"] > e6["macro_recall"]["mean"]),
        "3_kappa_not_lower_than_E6_by_more_than_0.02": (e7["quadratic_kappa"]["mean"], ">=", e6["quadratic_kappa"]["mean"] - 0.02,
                                                        e7["quadratic_kappa"]["mean"] >= e6["quadratic_kappa"]["mean"] - 0.02),
        "4_overgrading_by_2_or_more_does_not_increase_vs_E6": (e7["overgraded_by_2_or_more"]["mean"], "<=", e6["overgraded_by_2_or_more"]["mean"],
                                                               e7["overgraded_by_2_or_more"]["mean"] <= e6["overgraded_by_2_or_more"]["mean"]),
        "5_severe_recall_not_below_E0_mean_minus_sd": (e7["severe_recall"]["mean"], ">=", e0["severe_recall"]["mean"] - e0["severe_recall"]["sd"],
                                                       e7["severe_recall"]["mean"] >= e0["severe_recall"]["mean"] - e0["severe_recall"]["sd"]),
    }
    decision = {k: {"e7_value": v[0], "operator": v[1], "threshold": v[2], "pass": bool(v[3])} for k, v in rule.items()}
    out = {"scope": "validation only (163 ACNE04 photos); not a test result", "checks": checks, "table": table,
           "pooled_confusion_matrices_rows_true_cols_predicted": cm, "decision_rule": decision,
           "all_conditions_pass": all(d["pass"] for d in decision.values()),
           "csv_from_colab": list(csv.DictReader(open(long(RUNS / "summary_e7_validation.csv"), encoding="utf-8")))}
    (OUT / "e7_verified.json").write_text(json.dumps(out, indent=2, default=float), encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colour = {"E0": "#9aa5b1", "E6": "#4c78a8", "E7": "#2a7f62"}
    show = ["accuracy", "macro_recall", "macro_f1", "severe_recall", "very_severe_recall", "within_one_grade"]
    fig, ax = plt.subplots(figsize=(10, 4.3))
    for j, n in enumerate(NAMES):
        key = n[:2]
        ax.bar(np.arange(len(show)) + (j - 1) * 0.27, [table[n][m]["mean"] * 100 for m in show], 0.27,
               yerr=[table[n][m]["sd"] * 100 for m in show], capsize=3, color=colour[key], label=n.split("_")[0])
    ax.set_xticks(range(len(show)), [m.replace("_", " ") for m in show])
    ax.set_ylabel("%"); ax.set_ylim(40, 105); ax.legend(ncol=3)
    ax.set_title("E0 vs E6 vs E7: validation results, mean and SD of 3 seeds (163 photos, not a test result)", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "e7_comparison_chart.png", dpi=130); plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.9))
    for ax, n in zip(axes, NAMES):
        m = np.array(cm[n]); ax.imshow(m, cmap="Blues")
        for (i, j), v in np.ndenumerate(m):
            ax.text(j, i, v, ha="center", va="center", color="white" if v > m.max() / 2 else "black", fontsize=9)
        ax.set_xticks(range(4), ["mild", "mod", "sev", "v.sev"]); ax.set_yticks(range(4), ["mild", "mod", "sev", "v.sev"])
        ax.set_xlabel("predicted"); ax.set_ylabel("true"); ax.set_title(n.split("_")[0] + " (sum of 3 seeds)", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "e7_confusion_matrices.png", dpi=130); plt.close(fig)

    print(json.dumps({"checks": checks, "decision": decision, "all_pass": out["all_conditions_pass"]}, indent=1, default=float))
    for n in NAMES:
        print(n, " ".join(f"{m}={table[n][m]['mean']*100:.1f}±{table[n][m]['sd']*100:.1f}" if m not in ("quadratic_kappa", "ece", "nll", "brier")
                          else f"{m}={table[n][m]['mean']:.3f}±{table[n][m]['sd']:.3f}" for m in metrics))
    for n in NAMES:
        print(n, "per-seed severe", table[n]["severe_recall"]["per_seed"], "cm", cm[n])


if __name__ == "__main__":
    main()
