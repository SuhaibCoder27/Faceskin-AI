"""Train the acne severity model (EfficientNetB0).

    python training/train_acne.py --data datasets/acne

With the extracted ACNE04 Classification archive, its official labels and
train/test lists are used. Otherwise one folder per class is read
(names translated by data/acne_label_map.json).
"""
from common import run

if __name__ == "__main__":
    run("acne", "efficientnet", "Train the acne severity classifier")
