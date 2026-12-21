"""Transfer-learning training used by both the scripts and the Colab notebooks.

Steps: prepare_data -> train_model -> finish (evaluate and export).
"""
import argparse
import csv
import json
import platform
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from modules import face_detection, preprocessing  # noqa: E402
from training.dataset_tools import (read_image, scan_acne04, scan_dataset,  # noqa: E402,F401
                                    split_by_subject, write_report)

IMAGE_SIZE = preprocessing.IMAGE_SIZE
EVALUATION_DIR = config.BASE_DIR / "evaluation"
SKIN_CLASSES = ["dry", "normal", "oily"]
MINIMUM_PER_CLASS = 10       # only enough to run the code, not for good results


def parse_args(task: str, description: str):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--data", type=Path, default=config.DATASETS_DIR / task)
    parser.add_argument("--output", type=Path, default=config.MODELS_DIR / task,
                        help="where the app looks for the model")
    parser.add_argument("--evaluation", type=Path, default=EVALUATION_DIR / task)
    parser.add_argument("--epochs", type=int, default=20, help="epochs with the backbone frozen")
    parser.add_argument("--fine-tune-epochs", type=int, default=15)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-face-crop", action="store_true",
                        help="use images as they are instead of cropping the face")
    parser.add_argument("--fold", type=int, default=0, help="official ACNE04 fold (0-4)")
    parser.add_argument("--dataset-name", default="not recorded",
                        help="name and source of the dataset, saved with the model")
    parser.add_argument("--weights", default="imagenet",
                        help="'imagenet' or 'none' (none is only for testing the code)")
    return parser.parse_args()


def acne_mapping() -> dict:
    return json.loads((config.DATA_DIR / "acne_label_map.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------ data
def load_images(samples: list, classes: list, crop_faces: bool):
    images, labels, cropped = [], [], 0
    for path, label, _ in samples:
        image = read_image(path)
        if crop_faces:
            face = preprocessing.face_for_model(image)
            if face is not None:          # close-up skin photos may have no face
                image, cropped = face, cropped + 1
        images.append(preprocessing.to_model_input(image, IMAGE_SIZE))
        labels.append(classes.index(label))
    return np.array(images, dtype=np.uint8), np.array(labels), cropped


def prepare_data(task: str, data: Path, evaluation: Path, seed: int = 42,
                 crop_faces: bool = True, fold: int = 0, acne_crop: bool = False) -> dict:
    """Check the dataset, split it, save statistics and load the pictures."""
    data = Path(data)
    if task == "skin_type":
        samples, report = scan_dataset(data, SKIN_CLASSES)
        classes = SKIN_CLASSES
        splits = split_by_subject(samples, seed)
    else:
        mapping = acne_mapping()
        try:
            trainval, test, report = scan_acne04(data, mapping["acne04_levels"], fold)
            train, val, _ = split_by_subject(trainval, seed, ratios=(0.85, 0.15, 0))
            splits, samples = (train, val, test), trainval + test
            # V1 used whole photos. acne_crop=True cuts the face out exactly as the app does (where a face
            # is found), so training photos look like the photos the app sends to the model.
            crop_faces = acne_crop
        except FileNotFoundError:
            samples, report = scan_dataset(data, mapping["classes"], mapping["folders"])
            splits = split_by_subject(samples, seed)
        found = {s[1] for s in samples}
        classes = [c for c in mapping["classes"] if c in found]

    counts = Counter(s[1] for s in samples)
    print("Images per class:", {c: counts[c] for c in classes})
    for key, value in report.items():
        if isinstance(value, list) and value:
            print(f"{key}: {len(value)}, for example {value[:3]}")
    short = [c for c in classes if counts[c] < MINIMUM_PER_CLASS]
    if len(classes) < 2 or short:
        raise SystemExit(f"Not enough data in {data}: need at least {MINIMUM_PER_CLASS} "
                         f"images per class. Too few: {short or 'classes missing'}. "
                         "No model was created.")
    if not report["has_subject_ids"]:
        print("WARNING: no subject identifiers, so photos of one person may be in different "
              "splits and results may look better than they are.")

    write_report(Path(evaluation), dict(zip(("train", "validation", "test"), splits)),
                 classes, report)
    arrays = {}
    for name, part in zip(("train", "validation", "test"), splits):
        images, labels, cropped = load_images(part, classes, crop_faces)
        arrays[name] = (images, labels)
        print(f"{name}: {len(labels)} images, face cropped in {cropped}")
    return {"task": task, "classes": classes, "arrays": arrays, "face_crop": crop_faces,
            "subject_split": report["has_subject_ids"], "seed": seed}


# ------------------------------------------------------------ model
def build_model(backbone_name: str, class_count: int, weights):
    """Pre-trained network plus a small new classification head."""
    from tensorflow import keras
    from tensorflow.keras import layers

    inputs = keras.Input((IMAGE_SIZE, IMAGE_SIZE, 3))
    # These augmentation layers change pictures during training only.
    x = layers.RandomFlip("horizontal")(inputs)
    x = layers.RandomRotation(0.05)(x)
    x = layers.RandomZoom(0.1)(x)
    x = layers.RandomContrast(0.1)(x)
    x = layers.RandomBrightness(0.1, value_range=(0, 255))(x)
    if backbone_name == "mobilenet":
        x = layers.Rescaling(1 / 127.5, offset=-1)(x)       # MobileNetV2 expects -1..1
        backbone = keras.applications.MobileNetV2(
            include_top=False, weights=weights, input_shape=(IMAGE_SIZE, IMAGE_SIZE, 3))
    else:                                                    # EfficientNet expects 0..255
        backbone = keras.applications.EfficientNetB0(
            include_top=False, weights=weights, input_shape=(IMAGE_SIZE, IMAGE_SIZE, 3))
    backbone.trainable = False
    x = backbone(x, training=False)
    x = layers.GlobalAveragePooling2D(name="embedding")(x)
    x = layers.Dropout(0.3)(x)
    outputs = layers.Dense(class_count, activation="softmax", name="classes")(x)
    return keras.Model(inputs, outputs), backbone


def class_weights(labels: np.ndarray, class_count: int) -> dict:
    """Classes with fewer pictures count for more during training."""
    present = Counter(labels.tolist())
    return {i: len(labels) / (class_count * present[i]) for i in range(class_count) if present[i]}


def training_signature(data: dict, backbone_name: str, epochs: int, fine_tune_epochs: int,
                       batch_size: int, weights) -> str:
    """Fingerprint of everything that decides what a training run does.

    Saved progress is reused only when this matches, so an old half-finished run can never
    be mistaken for a run with different data or settings.
    """
    import hashlib
    y_train = data["arrays"]["train"][1]
    parts = {"backbone": backbone_name, "classes": data["classes"], "seed": data["seed"],
             "sizes": {k: int(len(v[1])) for k, v in data["arrays"].items()},
             "train_labels": hashlib.sha256(y_train.tobytes()).hexdigest(),
             "epochs": epochs, "fine_tune_epochs": fine_tune_epochs, "batch": batch_size,
             "weights": str(weights)}
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:16]


def read_training_log(path: Path) -> dict:
    keys = ("loss", "val_loss", "accuracy", "val_accuracy")
    history = {k: [] for k in keys}
    if Path(path).exists():
        with open(path, encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                for k in keys:
                    history[k].append(float(row[k]))
    return history


def train_model(data: dict, backbone_name: str, output: Path, evaluation: Path,
                epochs: int = 20, fine_tune_epochs: int = 15, batch_size: int = 32,
                weights="imagenet", resume_dir: Path = None):
    """Two stages: train the new head, then fine-tune the last layers.

    Progress is saved after every epoch in resume_dir (use a Google Drive folder on Colab).
    If the session is interrupted, call this function again with the same arguments: it
    carries on from the last finished epoch. The early-stopping patience counter restarts.
    """
    import shutil
    from tensorflow import keras
    keras.utils.set_random_seed(data["seed"])

    output, evaluation = Path(output), Path(evaluation)
    output.mkdir(parents=True, exist_ok=True)
    evaluation.mkdir(parents=True, exist_ok=True)
    temporary = resume_dir is None
    resume = Path(resume_dir) if resume_dir else output / "_resume"
    state_file, log_file = resume / "state.json", resume / "training_log.csv"
    best_file, stage1_end = resume / "best.weights.h5", resume / "stage1_end.weights.h5"

    signature = training_signature(data, backbone_name, epochs, fine_tune_epochs, batch_size, weights)
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    if state.get("signature") != signature:
        if state:
            print("Saved progress belongs to different data or settings: starting from the beginning.")
        shutil.rmtree(resume, ignore_errors=True)
        state = {"signature": signature}
    else:
        print("Saved progress found: resuming.", {k: v for k, v in state.items() if k != "signature"})
    resume.mkdir(parents=True, exist_ok=True)

    def save_state(**changes):
        state.update(changes)
        state_file.write_text(json.dumps(state), encoding="utf-8")

    (x_train, y_train), validation = data["arrays"]["train"], data["arrays"]["validation"]
    model, backbone = build_model(backbone_name, len(data["classes"]), weights)
    fit = dict(x=x_train, y=y_train, validation_data=validation, batch_size=batch_size,
               class_weight=class_weights(y_train, len(data["classes"])), verbose=2)

    def stage(name, learning_rate, count):
        model.compile(optimizer=keras.optimizers.Adam(learning_rate),
                      loss="sparse_categorical_crossentropy", metrics=["accuracy"])
        so_far = read_training_log(log_file)["val_loss"]
        callbacks = [
            # restores the model, optimiser and epoch number after an interruption
            keras.callbacks.BackupAndRestore(str(resume / f"{name}_backup")),
            keras.callbacks.ModelCheckpoint(str(best_file), monitor="val_loss",
                                            save_best_only=True, save_weights_only=True,
                                            initial_value_threshold=min(so_far) if so_far else None),
            keras.callbacks.EarlyStopping(monitor="val_loss", patience=6),
            keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=3,
                                              min_lr=1e-7),
            keras.callbacks.CSVLogger(str(log_file), append=True),
        ]
        model.fit(epochs=count, callbacks=callbacks, **fit)

    if not state.get("complete"):
        if not state.get("stage1_done"):
            stage("stage1", 1e-3, epochs)
            model.save_weights(str(stage1_end))
            save_state(stage1_done=True, head_epochs=len(read_training_log(log_file)["loss"]))
        else:
            model.load_weights(str(stage1_end))
        if fine_tune_epochs:
            backbone.trainable = True
            for layer in backbone.layers[:-30]:
                layer.trainable = False
            for layer in backbone.layers:
                if isinstance(layer, keras.layers.BatchNormalization):
                    layer.trainable = False
            stage("stage2", 1e-5, fine_tune_epochs)
        save_state(complete=True)

    model.load_weights(str(best_file))       # the best epoch of both stages
    history = read_training_log(log_file)
    shutil.copy(log_file, evaluation / "training_log.csv")
    save_curves(history, evaluation, state["head_epochs"])
    if temporary:
        shutil.rmtree(resume, ignore_errors=True)
    return model, history


def save_curves(history: dict, output: Path, head_epochs: int):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    (output / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    for metric in ("loss", "accuracy"):
        figure, axis = plt.subplots(figsize=(6, 4))
        axis.plot(history[metric], label="training")
        axis.plot(history["val_" + metric], label="validation")
        if len(history[metric]) > head_epochs:
            axis.axvline(head_epochs - 0.5, color="grey", ls="--", label="fine-tuning starts")
        axis.set_title(metric.title())
        axis.set_xlabel("epoch")
        axis.legend()
        figure.tight_layout()
        figure.savefig(output / f"{metric}_curve.png", dpi=150)
        plt.close(figure)


# ------------------------------------------------------------ evaluation
def fit_temperature(probabilities: np.ndarray, labels: np.ndarray) -> float:
    """Pick the temperature that gives the lowest validation log-loss."""
    logs = np.log(np.clip(probabilities, 1e-12, 1.0))

    def loss(temperature):
        scaled = logs / temperature
        scaled -= scaled.max(axis=1, keepdims=True)
        log_total = np.log(np.exp(scaled).sum(axis=1))
        return float((log_total - scaled[np.arange(len(labels)), labels]).mean())

    return float(min(np.linspace(0.5, 5.0, 91), key=loss))


def compute_metrics(probabilities: np.ndarray, labels: np.ndarray, classes: list,
                    threshold: float = config.CONFIDENCE_THRESHOLD) -> dict:
    from sklearn.metrics import classification_report, confusion_matrix

    predicted = probabilities.argmax(axis=1)
    ids = list(range(len(classes)))
    report = classification_report(labels, predicted, labels=ids, target_names=classes,
                                   output_dict=True, zero_division=0)
    sure = probabilities.max(axis=1) >= threshold
    return {
        "images": int(len(labels)),
        "accuracy": float((predicted == labels).mean()),
        "macro_precision": report["macro avg"]["precision"],
        "macro_recall": report["macro avg"]["recall"],
        "macro_f1": report["macro avg"]["f1-score"],
        "per_class": {c: report[c] for c in classes},
        "confusion_matrix": confusion_matrix(labels, predicted, labels=ids).tolist(),
        "confidence_threshold": threshold,
        "share_shown_as_certain": float(sure.mean()),
        "accuracy_when_certain": float((predicted[sure] == labels[sure]).mean()) if sure.any() else None,
    }


def reliability_bins(probabilities: np.ndarray, labels: np.ndarray, bins: int = 10):
    """Expected calibration error and, per confidence bin, (confidence, accuracy, count)."""
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == labels
    index = np.minimum((confidence * bins).astype(int), bins - 1)
    table, error = [], 0.0
    for b in range(bins):
        inside = index == b
        if inside.any():
            mean_confidence, accuracy = float(confidence[inside].mean()), float(correct[inside].mean())
            table.append((mean_confidence, accuracy, int(inside.sum())))
            error += inside.mean() * abs(mean_confidence - accuracy)
    return float(error), table


def save_calibration(raw, calibrated, labels, output: Path, name: str, temperature: float):
    """How well the confidence matches the hit rate, before and after temperature scaling."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    result = {"temperature": float(temperature), "images": int(len(labels))}
    figure, axis = plt.subplots(figsize=(5, 4))
    axis.plot([0, 1], [0, 1], color="grey", ls="--", label="perfect")
    for key, values in (("before", np.asarray(raw, dtype=np.float64)), ("after", calibrated)):
        error, table = reliability_bins(values, labels)
        log_loss = float(-np.log(np.clip(values[np.arange(len(labels)), labels], 1e-12, 1)).mean())
        result[key] = {"expected_calibration_error": error, "log_loss": log_loss,
                       "bins": [{"confidence": c, "accuracy": a, "images": n} for c, a, n in table]}
        axis.plot([t[0] for t in table], [t[1] for t in table], marker="o", label=f"{key} scaling")
    axis.set_xlabel("confidence")
    axis.set_ylabel("share correct")
    axis.set_title(f"Reliability ({name} set)")
    axis.legend()
    figure.tight_layout()
    figure.savefig(Path(output) / f"{name}_reliability.png", dpi=150)
    plt.close(figure)
    (Path(output) / f"{name}_calibration.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


def evaluate(model, images, labels, classes: list, output: Path, name: str = "test",
             temperature: float = 1.0) -> dict:
    """Accuracy, per-class precision/recall/F1 and a confusion matrix."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import ConfusionMatrixDisplay, classification_report
    from modules.classifier_base import calibrate

    raw = model.predict(images.astype(np.float32), verbose=0)
    probabilities = np.array([calibrate(row, temperature) for row in raw])
    result = compute_metrics(probabilities, labels, classes)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    save_calibration(raw, probabilities, labels, output, name, temperature)
    (output / f"{name}_metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (output / f"{name}_report.txt").write_text(classification_report(
        labels, probabilities.argmax(axis=1), labels=list(range(len(classes))),
        target_names=classes, zero_division=0, digits=3), encoding="utf-8")
    ConfusionMatrixDisplay(np.array(result["confusion_matrix"]),
                           display_labels=classes).plot(cmap="BuGn", values_format="d")
    plt.tight_layout()
    plt.savefig(output / f"{name}_confusion_matrix.png", dpi=150)
    plt.close("all")
    save_misclassified(images, labels, probabilities, classes, output, name)
    return result


def save_misclassified(images, labels, probabilities, classes: list, output: Path,
                       name: str = "test", most: int = 24):
    """Every prediction goes to a CSV; the most confident mistakes go to a picture sheet."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    predicted, confidence = probabilities.argmax(axis=1), probabilities.max(axis=1)
    with open(Path(output) / f"{name}_predictions.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["index", "true", "predicted", "confidence", "correct"])
        for i in range(len(labels)):
            writer.writerow([i, classes[labels[i]], classes[predicted[i]],
                             round(float(confidence[i]), 3), bool(labels[i] == predicted[i])])
    wrong = np.flatnonzero(predicted != labels)
    wrong = wrong[np.argsort(-confidence[wrong])][:most]
    if not len(wrong):
        return
    columns = min(6, len(wrong))
    rows = -(-len(wrong) // columns)
    figure, axes = plt.subplots(rows, columns, figsize=(2.4 * columns, 2.8 * rows), squeeze=False)
    for axis in axes.flat:
        axis.axis("off")
    for axis, i in zip(axes.flat, wrong):
        axis.imshow(images[i].astype(np.uint8))
        axis.set_title(f"true {classes[labels[i]]}\npred {classes[predicted[i]]} {confidence[i]:.0%}",
                       fontsize=7)
    figure.suptitle("Most confident mistakes on the test set", fontsize=9)
    figure.tight_layout()
    figure.savefig(Path(output) / f"{name}_misclassified.jpg", dpi=110)
    plt.close(figure)


def model_notes(data: dict) -> list:
    """Warnings saved with the model and shown beside its predictions."""
    if data["task"] == "skin_type":
        return ["Skin type from one photo is an estimate; oiliness and dryness change "
                "during the day and with lighting.",
                "Experimental: learned from a public dataset with undocumented labels. A result "
                "means agreement with those labels, not a clinical skin type."]
    notes = ["Trained on ACNE04-style close-up photos taken from a side angle; a front "
             "selfie may be graded less accurately."]
    if "none" not in data["classes"]:
        notes.append("This model has never seen clear skin, so it cannot report 'no acne'.")
    return notes


def finish(data: dict, model, backbone_name: str, output: Path, evaluation: Path,
           dataset_name: str = "not recorded") -> dict:
    """Calibrate on validation, test once, then export for the app."""
    output, evaluation, classes = Path(output), Path(evaluation), data["classes"]
    x_val, y_val = data["arrays"]["validation"]
    temperature = fit_temperature(model.predict(x_val.astype(np.float32), verbose=0), y_val)
    result = evaluate(model, *data["arrays"]["test"], classes, evaluation, "test", temperature)

    import keras
    import tensorflow
    model.save(output / "model.keras")
    (output / "class_labels.json").write_text(json.dumps(classes), encoding="utf-8")
    (output / "preprocessing.json").write_text(json.dumps(preprocessing.CONFIG, indent=2),
                                               encoding="utf-8")
    metadata = {
        "classes": classes, "image_size": IMAGE_SIZE, "backbone": backbone_name,
        "face_crop": data["face_crop"], "preprocessing": preprocessing.CONFIG, "temperature": round(temperature, 3),
        "confidence_threshold": config.CONFIDENCE_THRESHOLD, "notes": model_notes(data),
        "dataset": dataset_name, "subject_split": data["subject_split"], "seed": data["seed"],
        "images": {k: int(len(v[1])) for k, v in data["arrays"].items()},
        "test_accuracy": result["accuracy"], "test_macro_f1": result["macro_f1"],
        # face crops differ slightly between OpenCV builds, so it is recorded too
        "versions": {"tensorflow": tensorflow.__version__, "keras": keras.__version__,
                     "opencv": cv2.__version__,
                     "python": platform.python_version()},
    }
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (evaluation / "model_card.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Test set: {result['images']} unseen images, accuracy {result['accuracy']:.3f}, "
          f"macro F1 {result['macro_f1']:.3f}")
    print(f"Model saved to {output}\nReports saved to {evaluation}")
    return result


def read_split(evaluation: Path, split: str = "test") -> list:
    with open(Path(evaluation) / "split.csv", encoding="utf-8", newline="") as handle:
        return [(Path(r["path"]), r["class"], r["group"])
                for r in csv.DictReader(handle) if r["split"] == split]


def run(task: str, backbone_name: str, description: str):
    """Command-line entry point used by both training scripts."""
    args = parse_args(task, description)
    data = prepare_data(task, args.data, args.evaluation, args.seed,
                        not args.no_face_crop, args.fold)
    model, _ = train_model(data, backbone_name, args.output, args.evaluation,
                           args.epochs, args.fine_tune_epochs, args.batch_size,
                           None if args.weights == "none" else args.weights)
    finish(data, model, backbone_name, args.output, args.evaluation, args.dataset_name)
