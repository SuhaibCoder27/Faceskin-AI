"""Resume after interruption, misclassified-image output and preprocessing checks.

The pictures here are random noise and the networks are untrained. They test the training
CODE only. No accuracy figure from these tests is a result.
"""
import json

import numpy as np
import pytest

from modules import classifier_base, preprocessing
from training import common


def arrays(n, rng):
    return rng.integers(0, 255, (n, 224, 224, 3), dtype=np.uint8), np.arange(n) % 2


def make_data(seed=1):
    rng = np.random.default_rng(0)
    return {"task": "acne", "classes": ["mild", "moderate"], "seed": seed,
            "arrays": {"train": arrays(16, rng), "validation": arrays(8, rng), "test": arrays(8, rng)}}


def test_training_resumes_after_interruption(tmp_path, monkeypatch):
    from tensorflow import keras

    class Disconnect(keras.callbacks.Callback):
        def on_epoch_end(self, epoch, logs=None):
            if epoch == 1:
                raise RuntimeError("simulated disconnect")

    original, calls = keras.Model.fit, {"n": 0}

    def fit(self, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            kwargs["callbacks"] = list(kwargs["callbacks"]) + [Disconnect()]
        return original(self, *args, **kwargs)

    monkeypatch.setattr(keras.Model, "fit", fit)
    args = dict(backbone_name="efficientnet", output=tmp_path / "m", evaluation=tmp_path / "e",
                epochs=3, fine_tune_epochs=1, batch_size=8, weights=None,
                resume_dir=tmp_path / "r")
    with pytest.raises(RuntimeError):
        common.train_model(make_data(), **args)
    assert len(common.read_training_log(tmp_path / "r" / "training_log.csv")["loss"]) == 2

    _, history = common.train_model(make_data(), **args)
    assert len(history["loss"]) == 3 + 1                 # no epoch repeated, none lost
    _, again = common.train_model(make_data(), **args)   # finished run is not trained twice
    assert len(again["loss"]) == 4
    assert (tmp_path / "e" / "loss_curve.png").exists()


def test_saved_progress_is_ignored_when_the_data_changes(tmp_path):
    data = make_data()
    first = common.training_signature(data, "efficientnet", 3, 1, 8, None)
    data["arrays"]["train"][1][0] = 1 - data["arrays"]["train"][1][0]
    assert common.training_signature(data, "efficientnet", 3, 1, 8, None) != first
    assert common.training_signature(make_data(), "efficientnet", 4, 1, 8, None) != first


def test_misclassified_images_and_predictions_are_saved(tmp_path):
    rng = np.random.default_rng(1)
    images, labels = arrays(6, rng)
    probabilities = np.array([[.9, .1]] * 6)          # always predicts class 0
    common.save_misclassified(images, labels, probabilities, ["mild", "moderate"], tmp_path)
    rows = (tmp_path / "test_predictions.csv").read_text().splitlines()
    assert len(rows) == 7 and rows.count(rows[0]) == 1
    assert (tmp_path / "test_misclassified.jpg").exists()


def test_model_with_different_preprocessing_is_refused(tmp_path):
    base = {"classes": ["mild", "moderate"], "image_size": 224}
    path = tmp_path / "metadata.json"
    path.write_text(json.dumps({**base, "preprocessing": preprocessing.CONFIG}))
    assert classifier_base.read_metadata(path, ("mild", "moderate"))["image_size"] == 224
    path.write_text(json.dumps({**base, "preprocessing": {**preprocessing.CONFIG, "colour_order": "BGR"}}))
    with pytest.raises(classifier_base.ModelError):
        classifier_base.read_metadata(path, ("mild", "moderate"))
