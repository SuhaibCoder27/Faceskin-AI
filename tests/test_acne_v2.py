"""Acne V2 experiment code: shapes, ordinal probabilities and the no-test-set rule (random data, tiny runs)."""
import sys

import numpy as np
import pytest

import config
from training import acne_v2


def test_experiments_change_one_thing_each():
    base = acne_v2.settings("E0_baseline_V1_recipe")
    for name in acne_v2.EXPERIMENTS:
        diff = {k for k in base if acne_v2.settings(name)[k] != base[k]}
        assert len(diff) <= 2, (name, diff)   # E1 and E3 pair two knobs of the same idea


def test_every_model_outputs_four_probabilities_that_sum_to_one():
    x = np.random.default_rng(0).uniform(0, 255, (3, 224, 224, 3)).astype("float32")
    for name in ("E0_baseline_V1_recipe", "E6_ordinal_severity", "E10_resnet50"):
        _, export, _ = acne_v2.build(acne_v2.settings(name), weights=None)
        p = export.predict(x, verbose=0)
        assert p.shape == (3, 4) and np.allclose(p.sum(axis=1), 1, atol=1e-4) and (p >= -1e-6).all(), name


def test_ordinal_cumulative_outputs_are_ordered():
    train, _, _ = acne_v2.build(acne_v2.settings("E6_ordinal_severity"), weights=None)
    q = train.predict(np.random.default_rng(1).uniform(0, 255, (4, 224, 224, 3)).astype("float32"), verbose=0)
    assert (q[:, 0] >= q[:, 1] - 1e-6).all() and (q[:, 1] >= q[:, 2] - 1e-6).all()


def test_tiny_run_uses_validation_only_and_reports_kappa(tmp_path):
    rng = np.random.default_rng(2)
    def part(n):
        return rng.integers(0, 255, (n, 224, 224, 3), dtype=np.uint8), np.arange(n) % 4
    data = {"arrays": {"train": part(8), "validation": part(8), "test": part(8)}}
    r = acne_v2.run_experiment("E6_ordinal_severity", data, 1, weights=None, batch_size=4,
                               results_dir=tmp_path, epochs_override=(1, 1))
    assert r["split"] == "validation only" and "quadratic_kappa" in r["validation"]
    assert (tmp_path / "E6_ordinal_severity__seed1.json").exists()


def test_v2_never_touches_the_test_array():
    text = (config.BASE_DIR / "training" / "acne_v2.py").read_text(encoding="utf-8")
    assert 'arrays"]["test"' not in text.replace("'", '"')


def test_stages_name_real_experiments_and_start_with_the_control():

    for names in acne_v2.STAGES.values():
        assert names[0] == "E0_baseline_V1_recipe" and set(names) <= set(acne_v2.EXPERIMENTS)


def test_paired_comparison_keeps_v1_when_models_are_identical_and_needs_evidence_to_replace():
    import numpy as np
    from training import paired_eval
    rng = np.random.default_rng(3)
    y = rng.integers(0, 4, 284)
    v1 = np.where(rng.random(284) < 0.57, y, rng.integers(0, 4, 284))
    same = paired_eval.paired_comparison(y, v1, v1.copy(), resamples=300)
    assert same["replace_v1"] is False and same["mcnemar_exact_p"] == 1.0
    much_better = np.where(rng.random(284) < 0.95, y, rng.integers(0, 4, 284))
    assert paired_eval.paired_comparison(y, v1, much_better, resamples=300)["replace_v1"] is True
    with pytest.raises(ValueError):
        paired_eval.paired_comparison(y, v1[:-1], v1)


def test_final_test_notebook_is_gated_and_runs_only_once():
    import json
    text = (config.BASE_DIR / "training" / "FaceSkin_Acne_V2_FinalTest.ipynb").read_text(encoding="utf-8")
    assert "CONFIRM_RUN_ONCE" in text and "already exists" in text and "test_predictions.csv" in text
    json.loads(text)


def test_acne_crop_switch_defaults_to_v1_behaviour():
    import inspect
    from training import common
    assert inspect.signature(common.prepare_data).parameters["acne_crop"].default is False


# ------------------------------------------------------------ E7: weighted ordinal severity
def test_ordinal_sample_weights_balance_the_grades_and_keep_the_learning_scale():
    y = np.array([0] * 50 + [1] * 30 + [2] * 15 + [3] * 5)
    w = acne_v2.ordinal_sample_weights(y, acne_v2.class_weights(y))
    assert w.shape == y.shape and abs(w.mean() - 1.0) < 1e-6
    totals = [w[y == k].sum() for k in range(4)]
    assert np.allclose(totals, len(y) / 4)               # every grade carries the same total weight
    assert w[y == 3][0] > w[y == 2][0] > w[y == 1][0] > w[y == 0][0]
    assert acne_v2.class_weights(y) == {k: len(y) / (4 * (y == k).sum()) for k in range(4)}   # E0's own formula


def test_e7_differs_from_e6_by_the_weighting_only_and_old_records_are_untouched():
    import json
    e6, e7 = acne_v2.settings("E6_ordinal_severity"), acne_v2.settings("E7_weighted_ordinal_severity")
    assert {k for k in e7 if e7[k] != e6.get(k)} == {"ordinal_weighted"}
    assert "ordinal_weighted" not in e6 and "ordinal_weighted" not in acne_v2.settings("E0_baseline_V1_recipe")
    folder = config.BASE_DIR / "evaluation" / "acne_v2" / "experiments"
    for path in folder.glob("*__seed*.json"):
        saved = json.loads(open(("\\\\?\\" + str(path)) if sys.platform == "win32" else path, encoding="utf-8").read())
        assert saved["settings"] == acne_v2.settings(saved["experiment"]), path.name   # original records still match the code


def test_weighting_applied_tells_the_truth_about_e6():
    applied = {n: acne_v2.weighting_applied(acne_v2.settings(n)) for n in acne_v2.EXPERIMENTS}
    assert applied["E6_ordinal_severity"] == "none"                      # settings said class_weight=True, nothing was applied
    assert applied["E7_weighted_ordinal_severity"] == "ordinal_sample_weights"
    assert applied["E0_baseline_V1_recipe"] == "class_weight" and applied["E5_no_class_weights"] == "none"
    assert applied["E4_focal_loss"] == "focal_alpha"
    assert acne_v2.effective_settings(acne_v2.settings("E6_ordinal_severity"))["class_weight"] is False
    assert acne_v2.effective_settings(acne_v2.settings("E7_weighted_ordinal_severity"))["class_weight"] is True


def test_the_weights_really_reach_training_and_change_the_result(tmp_path, monkeypatch):
    import keras
    seen = []
    original = keras.Model.fit

    def spy(self, *args, **kwargs):
        seen.append(kwargs.get("sample_weight"))
        return original(self, *args, **kwargs)
    monkeypatch.setattr(keras.Model, "fit", spy)
    rng = np.random.default_rng(5)
    y = np.array([0, 0, 0, 0, 0, 1, 1, 2, 3, 3, 3, 0])               # unbalanced on purpose
    x = rng.integers(0, 255, (len(y), 224, 224, 3), dtype=np.uint8)
    val = (rng.integers(0, 255, (8, 224, 224, 3), dtype=np.uint8), np.arange(8) % 4)
    data = {"arrays": {"train": (x, y), "validation": val, "test": val}}
    runs = {}
    for name in ("E6_ordinal_severity", "E7_weighted_ordinal_severity"):
        seen.clear()
        runs[name] = acne_v2.run_experiment(name, data, 3, weights=None, batch_size=4,
                                            results_dir=tmp_path / name, epochs_override=(1, 1))
        runs[name]["_weights_seen"] = list(seen)
    assert all(w is None for w in runs["E6_ordinal_severity"]["_weights_seen"])
    sent = runs["E7_weighted_ordinal_severity"]["_weights_seen"]
    assert len(sent) == 2 and all(w is not None and len(w) == len(y) for w in sent)
    assert len(set(np.round(sent[0], 4))) == 4                           # four different weights, one per grade
    assert runs["E6_ordinal_severity"]["weighting_applied"] == "none"
    assert runs["E7_weighted_ordinal_severity"]["weighting_applied"] == "ordinal_sample_weights"
    assert runs["E6_ordinal_severity"]["validation_probabilities"] != runs["E7_weighted_ordinal_severity"]["validation_probabilities"]


def test_detailed_metrics_count_undergrading_overgrading_and_calibration():
    y = np.array([0, 1, 2, 3, 2, 3])
    probs = np.eye(4)[[0, 1, 1, 3, 3, 1]] * 0.9 + 0.025          # grade 2 -> 1 (under), 2 -> 3 (over), 3 -> 1 (under by 2)
    d = acne_v2.detailed_metrics(probs, y)
    assert d["undergrading_rate"] == pytest.approx(2 / 6) and d["overgrading_rate"] == pytest.approx(1 / 6)
    assert d["undergraded_by_2_or_more"] == pytest.approx(1 / 6) and d["overgraded_by_2_or_more"] == 0
    assert d["per_class_recall"]["mild"] == 1.0 and d["per_class_recall"]["severe"] == 0.0
    assert d["very_severe_recall"] == pytest.approx(0.5) and d["severe_or_above_recall"] == pytest.approx(0.5)
    assert np.array(d["confusion_matrix"]).sum() == 6 and 0 <= d["ece"] <= 1 and d["brier"] > 0
    perfect = acne_v2.detailed_metrics(np.eye(4)[y] * 0.97 + 0.01, y)
    assert perfect["macro_recall"] == 1.0 and perfect["undergrading_rate"] == perfect["overgrading_rate"] == 0
