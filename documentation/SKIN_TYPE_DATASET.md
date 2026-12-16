# Skin type dataset (oily, dry, normal): inspected and cleaned, experimental only

**16 December 2026.** Downloaded by the project owner from Kaggle, inspected and cleaned on this computer.
The download in `%USERPROFILE%\FaceSkin_Skin_Dataset\` was not changed (checked by hashing every file
before and after). The Kaggle page lists **Apache 2.0** (the uploader's claim); provenance, labelling
method and consent are **not stated**, and the bundled README adds nothing.

Use only as *experimental*: any result means "agreement with an undocumented uploader's
labels", never clinical accuracy.

## What the download really contains

- 3,152 JPEG files, all 640 x 640, in `train`, `valid` and `test` folders of `dry`, `normal`, `oily`. No damaged files.
- It is a pre-augmented export: files are named `<source id>_jpg.rf.<version>.jpg` (rotated, mirrored,
  noisy, padded with black). There are only **1,127 source ids**.
- **The uploader's split leaks:** 33 source ids appear in more than one of train, valid and test.
- **The labels are noisy:** the same photograph is found under different classes.

| Class | Files | After cleaning |
|---|---|---|
| dry | 758 | 306 |
| normal | 1,274 | 425 |
| oily | 1,120 | 306 |
| total | 3,152 | **1,037** |

| Excluded files | Count |
|---|---|
| `augmented_copy` (another version of a kept photo) | 1,402 |
| `exact_duplicate` | 424 |
| `same_photo_label_conflict` | 115 |
| `mirrored_duplicate` | 72 |
| `resized_or_cropped_copy` | 70 |
| `near_duplicate_label_conflict` | 30 |
| `mirrored_label_conflict` | 2 |
| total | 2,115 |

Of the 1,127 source ids, 90 have no file left: 61 because of conflicting labels, 29 because they are
the same photo as another source id.

| Split (seed 42) | dry | normal | oily | total |
|---|---|---|---|---|
| train | 214 | 297 | 214 | 725 |
| validation | 46 | 64 | 46 | 156 |
| test | 46 | 64 | 46 | 156 |

No source photo and no identical file is in two splits (checked separately on the exported files).

## Looking at the pictures

Sample sheets of each class, the label conflicts and the matched pairs were viewed by eye (not every
picture).

- Mostly front or three-quarter faces, but also close-ups of nose, lips, cheek or eye, side views,
  stock and advertising photos, watermarks, sunglasses, face masks, heavy make-up or filters.
- Some are graphics: zoom circles drawing cracked skin, app screens, or the words "Oily" and "Dry"
  written on the face. A model can learn these instead of skin.
- Photos showing acne, rosacea or strong redness occur in the skin type classes.
- Nothing visible reliably separates the three classes in many samples.
- A face was found and cropped in 865 of 1,037 kept photos (607/725 train, 133/156 validation, 125/156
  test). The other 172 are used whole, including black padding, while the app always crops a face.
- Resolution is 640 x 640 for all files, though padding and upscaling mean the real detail varies. About
  2-3 % are very dark; blur was rare by the app's measure.

## Limits of the duplicate search

It combines identical bytes, picture fingerprints (also mirrored), source ids from file names, and
keypoint matching on pairs that an ImageNet network finds similar. In a viewed sample of 36 matched
pairs, roughly five were different photos (same text banner or similar studio shot): a few usable
photos are lost, which does not cause leakage. The same **person** in different photos is not
detected (some models clearly recur), and no subject identifiers exist, so test results are likely
optimistic.

| Item | Value |
|---|---|
| Exact name | Oily, Dry and Normal Skin Types Dataset |
| Owner | Shakya Dissanayake (Kaggle user `shakyadissanayake`) |
| Link | <https://www.kaggle.com/datasets/shakyadissanayake/oily-dry-and-normal-skin-types-dataset> |
| Size | 136,644,479 bytes (about 136.6 MB); about 3,153 files per the earlier research |
| Version / date | Version 1, last updated 20 February 2024; about 11,476 downloads |
| Licence | Apache 2.0, as claimed by the uploader on Kaggle |
| Folders (per the description) | Train, Test, Validation |
| Kaggle "usability" score | 0.81 (a Kaggle metadata score, not a quality check) |

## How to download with your Kaggle account

Only you can do this; it needs your login.

1. Sign in at <https://www.kaggle.com>, open the link above, and read the dataset page and
   licence yourself.
2. **Easy way:** click **Download** (zip, about 137 MB). Unzip it.
3. **Command-line way:** Kaggle > profile picture > **Settings** > **API** > **Create New
   Token**. This downloads `kaggle.json`. Keep it private; never put it in this folder or git.
   Save it as `%USERPROFILE%\.kaggle\kaggle.json`, then:
   ```
   %USERPROFILE%\faceskin-venv\Scripts\python.exe -m pip install kaggle
   %USERPROFILE%\faceskin-venv\Scripts\kaggle.exe datasets download -d shakyadissanayake/oily-dry-and-normal-skin-types-dataset -p %USERPROFILE%\FaceSkin_Skin_Dataset --unzip
   ```
4. Unzip it into an empty folder, for example `%USERPROFILE%\FaceSkin_Skin_Dataset`, then run the
   inspection below. No files need to be moved or renamed by hand.

## Inspect and clean (one command each)

The second command has been run; its export folder `%USERPROFILE%\skin_type` must be deleted or renamed before repeating it. The duplicate search needs TensorFlow and takes several minutes.

Run from the project folder:

```
%USERPROFILE%\faceskin-venv\Scripts\python.exe scripts\inspect_skin_type_dataset.py --data %USERPROFILE%\FaceSkin_Skin_Dataset
%USERPROFILE%\faceskin-venv\Scripts\python.exe scripts\inspect_skin_type_dataset.py --data %USERPROFILE%\FaceSkin_Skin_Dataset --export %USERPROFILE%\skin_type --stage %USERPROFILE%\FaceSkin_Colab_Upload
```

The first only reads and reports. Look at the sample pictures before running the second. The
download is never changed. Output in `evaluation/skin_type/dataset/`:

| File | Content |
|---|---|
| `dataset_report.md`, `inspection.json` | counts per class and per uploader split, resolution, blur, darkness, faces found, duplicates, leakage, provenance, warnings |
| `excluded_files.csv` | every excluded file with its reason and the related file |
| `samples_<class>.jpg`, `conflicts.jpg` | pictures to check by eye (not committed to git) |
| `split.csv`, `dataset_stats.json`, `class_distribution.png` | the train/validation/test split (second command only) |

## Cleaning rules

| Excluded | Reason code |
|---|---|
| Not inside a dry, normal or oily folder | `no_class_folder` |
| Damaged or cut-off file | `corrupted` |
| Byte-identical copy (one is kept) | `exact_duplicate` |
| Identical picture under two classes (all copies removed) | `exact_label_conflict` |
| Near-identical or mirrored pictures under two classes | `near_duplicate_label_conflict`, `mirrored_label_conflict` |
| Left-right mirrored copy | `mirrored_duplicate` |
| Another version of the same source id (one is kept) | `augmented_copy` |
| Resized, cropped or rotated copy under another name | `resized_or_cropped_copy` |
| Any version of a photo that has two classes | `same_photo_label_conflict` |

One file is kept per photo, preferring the least rotated. Augmentation happens only during training,
inside the model. Small pictures and pictures without a detectable face are **reported, not removed**.
The split is 70/15/15, seed 42; the uploader's folders are ignored.

**Subject-level splitting:** used only if the download folder holds `subjects.csv` (columns
`file,subject`; file path relative to that folder). The dataset is not known to provide identifiers,
so the same person may appear in training and test. Rotated, cropped or recoloured copies of one
photo may also escape the duplicate check. Both make test results look better than they are.

## Before final training

Experimental training is approved. A defensible result also needs a small separate test set of
consented photos labelled by a dermatologist; without that, report the result as
"agreement with undocumented Kaggle labels".
