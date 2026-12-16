"""Does adding OpenCV colour/texture features improve the skin type model?

    python training/compare_fusion.py

Both options use the same simple classifier (logistic regression) on the same
pictures: A = CNN features only, B = CNN features + region measurements.
The answer is only meaningful with enough real labelled photos.
"""
import argparse
import json

import cv2
import numpy as np
from common import EVALUATION_DIR, SKIN_CLASSES, compute_metrics, read_split

from modules import face_landmarks, face_regions, feature_extraction, image_quality, preprocessing
from modules.skin_classifier import skin_type_model
from training.dataset_tools import read_image

MEASURES = ["redness", "shine", "texture", "roughness", "brightness", "lbp_uniformity",
            "saturation", "value"]


def region_vector(image):
    """Same measurements the app shows, or None if landmarks are not found."""
    scale = 512 / image.shape[1]
    image = cv2.resize(image, (512, int(image.shape[0] * scale)))
    landmarks = face_landmarks.find_landmarks(image)
    if landmarks is None:
        return None
    masks, _, failed = face_regions.extract_regions(image, landmarks)
    if failed:
        return None
    features = feature_extraction.extract_features(
        image, masks, image_quality.correct_lighting(image))
    return [features[r][m] for r in face_regions.REGIONS for m in MEASURES]


def collect(split, evaluation, embed, size):
    cnn, extra, labels = [], [], []
    for path, label, _ in read_split(evaluation, split):
        image = read_image(path)
        face = preprocessing.face_for_model(image)
        if face is None:
            continue
        vector = region_vector(face)
        if vector is None:
            continue
        batch = preprocessing.to_model_input(face, size)[np.newaxis].astype(np.float32)
        cnn.append(embed.predict(batch, verbose=0)[0])
        extra.append(vector)
        labels.append(SKIN_CLASSES.index(label))
    return np.array(cnn), np.array(extra), np.array(labels)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--minimum", type=int, default=100,
                        help="training pictures needed per class")
    args = parser.parse_args()
    if not skin_type_model.is_available():
        raise SystemExit("Train the skin type model first.")
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from tensorflow import keras

    model, metadata = skin_type_model.load()
    embed = keras.Model(model.inputs, model.get_layer("embedding").output)
    evaluation = EVALUATION_DIR / "skin_type"
    train = collect("train", evaluation, embed, metadata["image_size"])
    test = collect("test", evaluation, embed, metadata["image_size"])
    counts = np.bincount(train[2], minlength=3) if len(train[2]) else np.zeros(3)
    if counts.min() < args.minimum or not len(test[2]):
        raise SystemExit(f"Not enough usable face photos for a fair comparison "
                         f"(training per class: {counts.astype(int).tolist()}).")

    results = {"usable_train": int(len(train[2])), "usable_test": int(len(test[2]))}
    for name, columns in (("cnn_only", [0]), ("cnn_plus_opencv", [0, 1])):
        classifier = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=0.1))
        classifier.fit(np.hstack([train[i] for i in columns]), train[2])
        probabilities = classifier.predict_proba(np.hstack([test[i] for i in columns]))
        results[name] = compute_metrics(probabilities, test[2], SKIN_CLASSES)
        print(f"{name}: accuracy {results[name]['accuracy']:.3f}, "
              f"macro F1 {results[name]['macro_f1']:.3f}")
    (evaluation / "fusion_comparison.json").write_text(json.dumps(results, indent=2),
                                                       encoding="utf-8")
    print("Small differences can be chance. The app keeps the image-only model.")


if __name__ == "__main__":
    main()
