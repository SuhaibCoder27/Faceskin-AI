# Model training

**Status: no model has been trained on a real dataset.** The code is ready and has been run
only on random noise pictures to check that it does not crash.

## The two models

| | Skin type | Acne severity |
|---|---|---|
| Network | MobileNetV2, pre-trained on ImageNet | EfficientNetB0, pre-trained on ImageNet |
| Input | 224 x 224 RGB face | 224 x 224 RGB |
| Classes | dry, normal, oily | mild, moderate, severe, very severe (ACNE04) |
| Notebook | `training/FaceSkin_Skin_Type_Training.ipynb` | `training/FaceSkin_Acne_Severity_Training.ipynb` |
| Script | `training/train_skin_type.py` | `training/train_acne.py` |

## What the pipeline does

1. **Check the files.** Remove damaged pictures and exact copies. A picture found under two
   labels is removed, because one label must be wrong.
2. **Group related pictures.** Near-identical pictures (and the same person, if
   `subjects.csv` is given) always go into the same split.
3. **Split** 70% train, 15% validation, 15% test. For ACNE04 the official test list is kept
   and validation is taken from the official training list.
4. **Prepare images** with `modules/preprocessing.py`, the same code the app uses.
5. **Augment** training pictures only: flip, small rotation, zoom, contrast, brightness.
6. **Balance** classes with class weights.
7. **Stage 1:** train the new last layer. **Stage 2:** fine-tune the last 30 layers slowly.
   The best epoch is kept; training stops early and lowers the learning rate when stuck.
8. **Calibrate** confidence on the validation set (temperature scaling).
9. **Evaluate once** on the test set.
10. **Export** `model.keras`, `class_labels.json`, `metadata.json`.

## Running on your computer

Slow without an NVIDIA GPU; Colab is better ([COLAB_GUIDE.md](COLAB_GUIDE.md)).

```
python scripts/prepare_dataset.py skin_type --data datasets/skin_type   # check data first
python training/train_skin_type.py --data datasets/skin_type --dataset-name "name, version"
python training/train_acne.py --data datasets/acne --dataset-name "ACNE04 official"
```

Skin type folders:

```
datasets/skin_type/dry/    datasets/skin_type/normal/    datasets/skin_type/oily/
```

If a download has `train/valid/test` folders, copy all pictures of a class into one folder
(rename files that share a name). For acne, extract `Classification.tar` into
`datasets/acne/`.

## Uncertainty

A prediction below 60% calibrated confidence is shown as **Uncertain** and is not used for
skincare or diet advice.

## What the app cannot do

- Say "no acne" (unless a properly labelled clear-skin class is added).
- Count or locate spots, or name a skin disease.
- Recognise combination or sensitive skin from the photo.
- Refuse pictures that are unlike the training data. A confident answer can still be wrong.

## Do OpenCV features help the CNN?

`python training/compare_fusion.py` compares, with the same simple classifier:

- A: CNN features only
- B: CNN features plus region measurements (colour, shine, texture)

It needs a trained skin type model, the training pictures on this computer and at least 100
usable face photos per class. Close-up skin pictures without a whole face cannot be used.
**It has not been run**, so the app uses the image-only model. Shine, redness or texture
alone cannot reliably tell skin type.
