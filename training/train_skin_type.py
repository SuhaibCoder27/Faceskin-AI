"""Train the skin type model (MobileNetV2).

    python training/train_skin_type.py --data datasets/skin_type

Expects one folder per class: dry, normal, oily.
"""
from common import run

if __name__ == "__main__":
    run("skin_type", "mobilenet", "Train the oily/dry/normal classifier")
