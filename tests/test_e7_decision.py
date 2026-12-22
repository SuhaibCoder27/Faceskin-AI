"""The E7 decision was fixed before the run; these tests keep the recorded result tied to the raw run files and the rule unchanged."""
import json
import sys

import numpy as np

import config

OUT = config.BASE_DIR / "evaluation" / "acne_e7"
NAMES = ["E0_baseline_V1_recipe", "E6_ordinal_severity", "E7_weighted_ordinal_severity"]


def read(path):
    return json.loads(open(("\\\\?\\" + str(path)) if sys.platform == "win32" else path, encoding="utf-8").read())


def runs():
    return {(n, s): read(OUT / "runs" / f"{n}__seed{s}.json") for n in NAMES for s in (7, 42, 123)}


def mean(r, n, getter):
    return float(np.mean([getter(r[(n, s)]) for s in (7, 42, 123)]))


def test_rule_applied_to_the_raw_runs_matches_the_recorded_decision():
    r = runs()
    sev = lambda x: x["detailed"]["severe_recall"]
    rec = lambda x: x["detailed"]["macro_recall"]
    kap = lambda x: x["validation"]["quadratic_kappa"]
    over2 = lambda x: x["detailed"]["overgraded_by_2_or_more"]
    e0_sd = float(np.std([sev(r[(NAMES[0], s)]) for s in (7, 42, 123)]))
    passed = {
        "severe_vs_E6": mean(r, NAMES[2], sev) > mean(r, NAMES[1], sev),
        "macro_recall_vs_E6": mean(r, NAMES[2], rec) > mean(r, NAMES[1], rec),
        "kappa_within_0.02": mean(r, NAMES[2], kap) >= mean(r, NAMES[1], kap) - 0.02,
        "overgrading_2plus": mean(r, NAMES[2], over2) <= mean(r, NAMES[1], over2),
        "severe_vs_E0": mean(r, NAMES[2], sev) >= mean(r, NAMES[0], sev) - e0_sd,
    }
    recorded = read(OUT / "e7_verified.json")
    assert [d["pass"] for d in recorded["decision_rule"].values()] == list(passed.values())
    assert recorded["all_conditions_pass"] is False and not all(passed.values())
    assert passed == {"severe_vs_E6": True, "macro_recall_vs_E6": False, "kappa_within_0.02": False,
                      "overgrading_2plus": False, "severe_vs_E0": True}


def test_runs_are_complete_validation_only_and_weighted_as_intended():
    r = runs()
    assert all(x["split"] == "validation only" and len(x["validation_probabilities"]) == 163 for x in r.values())
    assert {r[(n, 42)]["weighting_applied"] for n in NAMES} == {"class_weight", "none", "ordinal_sample_weights"}
    assert r[(NAMES[1], 42)]["weighting_applied"] == "none" and r[(NAMES[2], 42)]["weighting_applied"] == "ordinal_sample_weights"
    assert r[(NAMES[2], 42)]["settings"]["ordinal_weighted"] is True


def test_decision_rule_text_in_the_notebook_is_unchanged():
    text = (config.BASE_DIR / "training" / "FaceSkin_Acne_E7_Weighted_Ordinal.ipynb").read_text(encoding="utf-8")
    for phrase in ("severe recall and macro recall are higher", "kappa is not lower by more than 0.02",
                   "overgrading by two or more grades does not rise", "severe recall is not worse than E0 minus its standard deviation"):
        assert phrase in text


def test_e0_and_e6_reproduced_the_earlier_records_exactly():
    old = config.BASE_DIR / "evaluation" / "acne_v2" / "experiments"
    for n in NAMES[:2]:
        for s in (7, 42, 123):
            assert read(old / f"{n}__seed{s}.json")["validation"] == runs()[(n, s)]["validation"]
