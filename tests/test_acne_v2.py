"""Acne V2 experiment code: shapes, ordinal probabilities and the no-test-set rule (random data, tiny runs)."""
import numpy as np

import config
from training import acne_v2


def test_experiments_change_one_thing_each():
    base = acne_v2.settings("E0_baseline_V1_recipe")
    for name in acne_v2.EXPERIMENTS:
        diff = {k for k in base if acne_v2.settings(name)[k] != base[k]}
        assert len(diff) <= 2, (name, diff)   # E1 and E3 pair two knobs of the same idea


def test_every_model_outputs_four_probabilities_that_sum_to_one():
    x = np.random.default_rng(0).uniform(0, 255, (3, 224, 224, 3)).astype("float32")
    for name in ("E0_baseline_V1_recipe", "E6_ordinal_severity", "E7_resnet50"):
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
