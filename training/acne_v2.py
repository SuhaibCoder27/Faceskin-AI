"""Acne Model V2 experiments: one change at a time, compared on VALIDATION data only.

Every experiment changes exactly one thing from the baseline (V1's recipe) so the effect of
that change can be seen. The test set is never used here. All models end in four softmax-like
probabilities (mild, moderate, severe, very_severe), so a winner loads in the app unchanged.
"""
import json
from pathlib import Path

import numpy as np

CLASSES = ["mild", "moderate", "severe", "very_severe"]

# name -> only the settings that differ from BASELINE
BASELINE = dict(backbone="efficientnet", loss="ce", class_weight=True, dropout=0.3, label_smoothing=0.0,
                augmentation="standard", head_lr=1e-3, finetune_lr=1e-5, schedule="plateau",
                ordinal=False, unfreeze=30, head_epochs=15, finetune_epochs=15)
EXPERIMENTS = {
    "E0_baseline_V1_recipe": {},
    "E1_cosine_schedule_higher_finetune_lr": dict(schedule="cosine", finetune_lr=3e-5),
    "E2_unfreeze_more_layers": dict(unfreeze=80),
    "E3_regularised_dropout_labelsmooth": dict(dropout=0.5, label_smoothing=0.1),
    "E4_focal_loss": dict(loss="focal"),
    "E5_no_class_weights": dict(class_weight=False),
    "E6_ordinal_severity": dict(ordinal=True),
    "E10_resnet50": dict(backbone="resnet50"),
    "E8_light_augmentation": dict(augmentation="light"),
    "E9_strong_augmentation": dict(augmentation="strong"),
    # E6 plus class weighting. E6 trained WITHOUT class weights (see ordinal_sample_weights), so this isolates the weighting.
    # "ordinal_weighted" is deliberately not in BASELINE: the saved E0-E6 records have no such key and must stay comparable.
    "E7_weighted_ordinal_severity": dict(ordinal=True, ordinal_weighted=True),
}

# Order to run them in. Stage 1 is the simplest first look; each idea is backed by the V1 error analysis
# (documentation/ACNE_MODEL_IMPROVEMENT.md): E6 neighbouring grades, E3 overfitting, E5 over-predicted severe.
# Stage 2 repeats the same list on face-cropped photos (the notebook's CROP switch) so training matches the app.
STAGES = {
    "stage1": ["E0_baseline_V1_recipe", "E6_ordinal_severity", "E3_regularised_dropout_labelsmooth", "E5_no_class_weights"],
    "stage2": ["E0_baseline_V1_recipe", "E6_ordinal_severity", "E3_regularised_dropout_labelsmooth", "E5_no_class_weights"],
    # The one extra controlled experiment: baseline, ordinal without weights, ordinal with weights.
    "e7": ["E0_baseline_V1_recipe", "E6_ordinal_severity", "E7_weighted_ordinal_severity"],
}


def settings(name: str) -> dict:
    return {**BASELINE, **EXPERIMENTS[name]}


def class_weights(y, classes=4) -> dict:
    """Inverse-frequency weights n / (K * n_c): the same formula E0 used. Training labels only."""
    counts = np.bincount(y, minlength=classes)
    return {i: len(y) / (classes * counts[i]) for i in range(classes)}


def ordinal_sample_weights(y, cw: dict) -> np.ndarray:
    """One weight per training photo for the ordinal loss.

    Why E6 had no class weights: Keras `class_weight=` only works for one integer label per photo. The ordinal model is
    trained on three 0/1 targets per photo, so the notebook code set class_weight=None for it, and E6 was therefore
    unweighted although its settings said class_weight=True.

    The loss per photo is the mean of 3 binary cross-entropies (one per threshold "grade > k"). Multiplying that photo's
    loss by cw[its grade] is exactly the class-weighted expected loss E0 minimises, so every grade carries the same total
    weight (n/K) whatever its size. Mean of the weights over the training set is 1, so the learning rate keeps its scale.
    """
    return np.array([cw[int(label)] for label in y], dtype=np.float32)


def weighting_applied(cfg: dict) -> str:
    """What actually weighted the loss in a run (the settings key alone is not enough to know)."""
    if not cfg["class_weight"]:
        return "none"
    if cfg["ordinal"]:
        return "ordinal_sample_weights" if cfg.get("ordinal_weighted") else "none"
    return "focal_alpha" if cfg["loss"] == "focal" else "class_weight"


def effective_settings(cfg: dict) -> dict:
    """Copy of the settings whose class_weight flag tells the truth (E6 says True but trained unweighted)."""
    fixed = dict(cfg)
    fixed["class_weight"] = weighting_applied(cfg) != "none"
    return fixed


# ------------------------------------------------------------ model
def _augment(x, level):
    from tensorflow.keras import layers
    if level == "none":
        return x
    if level == "light":
        x = layers.RandomFlip("horizontal")(x)
        return layers.RandomBrightness(0.05, value_range=(0, 255))(x)
    x = layers.RandomFlip("horizontal")(x)
    x = layers.RandomRotation(0.05 if level == "standard" else 0.10)(x)
    x = layers.RandomZoom(0.1 if level == "standard" else 0.2)(x)
    x = layers.RandomContrast(0.1 if level == "standard" else 0.25)(x)
    return layers.RandomBrightness(0.1 if level == "standard" else 0.2, value_range=(0, 255))(x)


def _resnet_input(x):
    """ResNet50 (Keras weights) wants BGR with the ImageNet mean removed; the app sends RGB 0-255.
    A fixed 1x1 convolution does the channel swap and mean subtraction inside the model."""
    import keras
    from tensorflow.keras import layers
    swap = np.zeros((1, 1, 3, 3), np.float32)
    for i in range(3):
        swap[0, 0, i, 2 - i] = 1.0
    conv = layers.Conv2D(3, 1, use_bias=True, trainable=False, name="rgb_to_caffe_bgr",
                         kernel_initializer=keras.initializers.Constant(swap),
                         bias_initializer=keras.initializers.Constant([-103.939, -116.779, -123.68]))
    return conv(x)


def build(cfg: dict, weights="imagenet", size=224):
    """Return (train_model, export_model, backbone). Both share weights; export gives 4 probabilities."""
    import keras
    from tensorflow.keras import layers
    inputs = keras.Input((size, size, 3))
    x = _augment(inputs, cfg["augmentation"])
    if cfg["backbone"] == "resnet50":
        x = _resnet_input(x)
        backbone = keras.applications.ResNet50(include_top=False, weights=weights, input_shape=(size, size, 3))
    else:
        backbone = keras.applications.EfficientNetB0(include_top=False, weights=weights,
                                                      input_shape=(size, size, 3))
    backbone.trainable = False
    x = backbone(x, training=False)
    x = layers.GlobalAveragePooling2D(name="embedding")(x)
    x = layers.Dropout(cfg["dropout"])(x)
    if not cfg["ordinal"]:
        out = layers.Dense(4, activation="softmax", name="classes")(x)
        model = keras.Model(inputs, out)
        return model, model, backbone
    # Ordinal: three "is the grade above k?" outputs; cumulative products keep them ordered.
    logit = layers.Dense(3, name="ordinal_logits")(x)
    log_sig = layers.Activation("log_sigmoid")(logit)
    tri = np.tril(np.ones((3, 3), np.float32))
    cum = layers.Dense(3, use_bias=False, trainable=False, name="cumulative",
                       kernel_initializer=keras.initializers.Constant(tri.T))(log_sig)
    above = layers.Activation("exponential", name="p_above")(cum)          # P(grade > k), decreasing
    train_model = keras.Model(inputs, above)
    to_probs = np.array([[-1, 1, 0, 0], [0, -1, 1, 0], [0, 0, -1, 1]], np.float32)
    probs = layers.Dense(4, trainable=False, name="class_probabilities",
                         kernel_initializer=keras.initializers.Constant(to_probs),
                         bias_initializer=keras.initializers.Constant([1, 0, 0, 0]))(above)
    return train_model, keras.Model(inputs, probs), backbone


def focal_loss(gamma=2.0, alpha=None):
    import tensorflow as tf

    def loss(y_true, y_pred):
        y_true = tf.cast(tf.reshape(y_true, [-1]), tf.int32)
        p = tf.clip_by_value(y_pred, 1e-7, 1.0)
        pt = tf.gather(p, y_true, batch_dims=1)
        weight = 1.0 if alpha is None else tf.gather(tf.constant(alpha, tf.float32), y_true)
        return tf.reduce_mean(-weight * tf.pow(1.0 - pt, gamma) * tf.math.log(pt))
    return loss


def ordinal_targets(y):
    return np.stack([(y > k).astype(np.float32) for k in range(3)], axis=1)


# ------------------------------------------------------------ metrics (validation)
def validation_metrics(probs: np.ndarray, y: np.ndarray) -> dict:
    from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score, recall_score
    pred = probs.argmax(axis=1)
    return {"accuracy": float(accuracy_score(y, pred)),
            "macro_f1": float(f1_score(y, pred, average="macro", labels=range(4), zero_division=0)),
            "severe_recall": float(recall_score(y, pred, labels=[2], average="macro", zero_division=0)),
            "quadratic_kappa": float(cohen_kappa_score(y, pred, weights="quadratic")),
            "within_one_grade": float((abs(pred - y) <= 1).mean())}


def detailed_metrics(probs: np.ndarray, y: np.ndarray, temperature: float = None) -> dict:
    """Balanced view of one run on VALIDATION data: per-class results, grading errors and calibration."""
    from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
    pred = probs.argmax(axis=1)
    precision, recall, f1, _ = precision_recall_fscore_support(y, pred, labels=range(4), zero_division=0)
    names = ["mild", "moderate", "severe", "very_severe"]
    wrong = pred != y
    out = {
        "macro_precision": float(precision.mean()), "macro_recall": float(recall.mean()), "macro_f1": float(f1.mean()),
        "per_class_recall": dict(zip(names, map(float, recall))),
        "per_class_precision": dict(zip(names, map(float, precision))),
        "severe_recall": float(recall[2]), "very_severe_recall": float(recall[3]),
        "severe_or_above_recall": float((pred[y >= 2] >= 2).mean()),
        "confusion_matrix": confusion_matrix(y, pred, labels=range(4)).tolist(),
        "undergrading_rate": float((pred < y).mean()), "overgrading_rate": float((pred > y).mean()),
        "undergraded_by_2_or_more": float((y - pred >= 2).mean()), "overgraded_by_2_or_more": float((pred - y >= 2).mean()),
        "mean_absolute_grade_error": float(np.abs(pred - y).mean()),
        "severe_or_above_undergraded_below_severe": float((pred[y >= 2] < 2).mean()),
    }
    out.update(calibration_metrics(probs, y, 1.0))
    if temperature:
        out["at_fitted_temperature"] = {"temperature": float(temperature), **calibration_metrics(probs, y, temperature)}
    return out


def calibration_metrics(probs: np.ndarray, y: np.ndarray, temperature: float = 1.0, bins: int = 10) -> dict:
    """Negative log-likelihood, Brier score and expected calibration error (ECE) after temperature scaling."""
    p = np.power(np.clip(probs, 1e-12, 1.0), 1.0 / temperature)
    p = p / p.sum(axis=1, keepdims=True)
    confidence, hit = p.max(axis=1), (p.argmax(axis=1) == y)
    edges = np.linspace(0, 1, bins + 1)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        inside = (confidence > lo) & (confidence <= hi)
        if inside.any():
            ece += inside.mean() * abs(hit[inside].mean() - confidence[inside].mean())
    onehot = np.eye(4)[y]
    return {"nll": float(-np.log(np.clip(p[np.arange(len(y)), y], 1e-12, 1)).mean()),
            "brier": float(((p - onehot) ** 2).sum(axis=1).mean()), "ece": float(ece),
            "mean_confidence": float(confidence.mean()), "share_confident_0_6": float((confidence >= 0.6).mean()),
            "accuracy_when_confident": float(hit[confidence >= 0.6].mean()) if (confidence >= 0.6).any() else None}


# ------------------------------------------------------------ one run
LAST_EXPORT_MODEL = None     # set by run_experiment(keep_model=True), for exporting one chosen candidate


def run_experiment(name: str, data: dict, seed: int, weights="imagenet", batch_size=32,
                   results_dir: Path = None, epochs_override: tuple = None, keep_model: bool = False) -> dict:
    """Train with one experiment's settings. Uses train and validation only. Skips finished runs."""
    from sklearn.utils.class_weight import compute_sample_weight  # noqa: F401
    import keras
    cfg = settings(name)
    if epochs_override:
        cfg["head_epochs"], cfg["finetune_epochs"] = epochs_override
    path = Path(results_dir) / f"{name}__seed{seed}.json" if results_dir else None
    if path and path.exists() and not keep_model:
        return json.loads(path.read_text())
    keras.utils.set_random_seed(seed)
    (x_tr, y_tr), (x_va, y_va) = data["arrays"]["train"], data["arrays"]["validation"]
    train_model, export_model, backbone = build(cfg, weights)
    cw = class_weights(y_tr) if cfg["class_weight"] else None
    alpha = [cw[i] for i in range(4)] if cw else None
    if cfg["ordinal"]:
        target_tr, target_va = ordinal_targets(y_tr), ordinal_targets(y_va)
        loss, class_weight = "binary_crossentropy", None     # Keras class_weight cannot take 3 targets per photo
        # E6 stops here (unweighted). E7 passes one weight per photo instead; the validation data stays unweighted.
        sample_weight = ordinal_sample_weights(y_tr, cw) if (cw and cfg.get("ordinal_weighted")) else None
        metric = "mae"
    else:
        target_tr, target_va = y_tr, y_va
        loss = focal_loss(2.0, alpha) if cfg["loss"] == "focal" else \
            keras.losses.SparseCategoricalCrossentropy(label_smoothing=cfg["label_smoothing"]) \
            if cfg["label_smoothing"] else "sparse_categorical_crossentropy"
        class_weight = None if cfg["loss"] == "focal" else cw
        sample_weight = None
        metric = "accuracy"
    steps = int(np.ceil(len(y_tr) / batch_size))
    best = {"val_loss": 9e9, "weights": None}

    class KeepBest(keras.callbacks.Callback):
        def on_epoch_end(self, epoch, logs=None):
            if logs["val_loss"] < best["val_loss"]:
                best["val_loss"], best["weights"] = logs["val_loss"], train_model.get_weights()

    def fit(lr, epochs, schedule):
        rate = keras.optimizers.schedules.CosineDecay(lr, steps * max(1, epochs)) if schedule == "cosine" else lr
        train_model.compile(optimizer=keras.optimizers.Adam(rate), loss=loss, metrics=[metric])
        cbs = [KeepBest(), keras.callbacks.EarlyStopping(monitor="val_loss", patience=6)]
        if schedule == "plateau":
            cbs.append(keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=3, min_lr=1e-7))
        return train_model.fit(x_tr.astype(np.float32), target_tr, validation_data=(x_va.astype(np.float32), target_va),
                               epochs=epochs, batch_size=batch_size, class_weight=class_weight,
                               sample_weight=sample_weight, callbacks=cbs, verbose=0)

    fit(cfg["head_lr"], cfg["head_epochs"], "plateau" if cfg["schedule"] == "plateau" else "cosine")
    backbone.trainable = True
    for layer in backbone.layers[:-cfg["unfreeze"]]:
        layer.trainable = False
    for layer in backbone.layers:
        if isinstance(layer, keras.layers.BatchNormalization):
            layer.trainable = False
    fit(cfg["finetune_lr"], cfg["finetune_epochs"], cfg["schedule"])
    train_model.set_weights(best["weights"])
    probs = export_model.predict(x_va.astype(np.float32), verbose=0)
    global LAST_EXPORT_MODEL
    if keep_model:
        LAST_EXPORT_MODEL = export_model
    result = {"experiment": name, "seed": seed, "settings": cfg, "validation": validation_metrics(probs, y_va),
              "best_val_loss": best["val_loss"], "split": "validation only",
              "weighting_applied": weighting_applied(cfg), "detailed": detailed_metrics(probs, y_va),
              "validation_probabilities": np.round(probs, 5).tolist()}
    if path and not keep_model:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2))
    return result


def summarise(results: list) -> list:
    """Mean and spread over seeds per experiment, sorted by validation macro-F1."""
    rows = {}
    for r in results:
        rows.setdefault(r["experiment"], []).append(r["validation"])
    table = []
    for name, runs in rows.items():
        row = {"experiment": name, "seeds": len(runs)}
        for k in runs[0]:
            values = np.array([x[k] for x in runs])
            row[k] = round(float(values.mean()), 3)
            row[k + "_sd"] = round(float(values.std()), 3)
        table.append(row)
    return sorted(table, key=lambda r: -r["macro_f1"])
