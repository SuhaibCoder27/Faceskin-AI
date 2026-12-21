"""Paired comparison of two classifiers on the SAME test photos.

Used once, at the very end, to decide whether a V2 candidate may replace V1. Both models are scored
on exactly the same images, so the comparison is paired: only images where they differ matter.

* McNemar exact test on correct / wrong (two-sided).
* Paired bootstrap (resampling test images with replacement) for the difference in accuracy,
  quadratic-weighted kappa and macro-F1: candidate minus V1, with a 95 % interval.

Decision rule, fixed BEFORE looking at any test result: the candidate replaces V1 only if the
95 % interval of the accuracy difference AND of the kappa difference both lie above zero.
Anything else keeps V1. (Both models were trained on a split with possible patient overlap, so
every number here is probably optimistic for real photos; see documentation/ACNE_MODEL_IMPROVEMENT.md.)
"""
import numpy as np


def _kappa(y, pred):
    from sklearn.metrics import cohen_kappa_score
    return cohen_kappa_score(y, pred, weights="quadratic", labels=[0, 1, 2, 3])


def _f1(y, pred):
    from sklearn.metrics import f1_score
    return f1_score(y, pred, average="macro", labels=[0, 1, 2, 3], zero_division=0)


def paired_comparison(y, pred_v1, pred_v2, resamples: int = 5000, seed: int = 0) -> dict:
    from scipy.stats import binomtest
    y, a, b = (np.asarray(v) for v in (y, pred_v1, pred_v2))
    if not (len(y) == len(a) == len(b)):
        raise ValueError("the three arrays must describe the same images")
    right_a, right_b = a == y, b == y
    only_a, only_b = int((right_a & ~right_b).sum()), int((~right_a & right_b).sum())
    discordant = only_a + only_b
    p = float(binomtest(only_b, discordant, 0.5).pvalue) if discordant else 1.0

    rng = np.random.default_rng(seed)
    n = len(y)
    metrics = {"accuracy": lambda t, p_: float((p_ == t).mean()), "quadratic_kappa": _kappa, "macro_f1": _f1}
    out = {"images": n, "v1_correct": int(right_a.sum()), "v2_correct": int(right_b.sum()),
           "only_v1_correct": only_a, "only_v2_correct": only_b, "mcnemar_exact_p": round(p, 4), "difference_v2_minus_v1": {}}
    draws = rng.integers(0, n, size=(resamples, n))
    for name, fn in metrics.items():
        observed = fn(y, b) - fn(y, a)
        diffs = np.array([fn(y[i], b[i]) - fn(y[i], a[i]) for i in draws])
        low, high = np.percentile(diffs, [2.5, 97.5])
        out["difference_v2_minus_v1"][name] = {"observed": round(float(observed), 4),
                                               "ci95_low": round(float(low), 4), "ci95_high": round(float(high), 4)}
    d = out["difference_v2_minus_v1"]
    out["replace_v1"] = bool(d["accuracy"]["ci95_low"] > 0 and d["quadratic_kappa"]["ci95_low"] > 0)
    out["decision"] = ("V2 replaces V1: both intervals are above zero." if out["replace_v1"]
                       else "Keep V1: the improvement is not shown beyond chance on these test photos.")
    return out
