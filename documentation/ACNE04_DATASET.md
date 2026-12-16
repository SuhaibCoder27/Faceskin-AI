# ACNE04: what was downloaded and what it contains

All numbers on this page were **counted from the downloaded files** on 15 December 2026
(`scripts/prepare_dataset.py`, `scripts/inspect_acne04.py`). The images are in
`datasets/acne/` and are not committed to git.

## Source and terms

| Item | Value |
|---|---|
| Dataset | ACNE04, `Classification.tar` |
| Authors | Wu et al., "Joint Acne Image Grading and Counting via Label Distribution Learning", ICCV 2019 |
| Where it came from | The Google Drive folder linked from the authors' own repository, <https://github.com/xpwu95/LDL> (folder `18yJcHXhzOv7H89t-Lda6phheAicLqMuZ`, file `Classification.tar`) |
| Terms | The repository says: "This work is free for academic usage. For other purposes, please contact Xiaoping Wu." There is no licence file. This project is an academic (final-year) project; **do not use the images or a model trained on them commercially.** |
| File size | 1,130,155,008 bytes (about 1.1 GB, matches the published size) |
| SHA-256 | `2B426A5266DC6725BE6EC1ED01C9C256777940813BA15AF1E15EBDDA753C3DD3` |
| Archive contents | 1,457 JPEG images in `JPEGImages/` and 10 list files `NNEW_trainval_N.txt` / `NNEW_test_N.txt` (N = 0-4, the five official folds) |

The authors do not publish a checksum, so the hash above only proves that the file we hold
is the one we extracted.

## Labels

Each list line is `file_name  level  lesion_count`. Levels 0-3 are kept exactly as given:

| Level | Class name used here | Lesion count (Hayashi) | Counts seen in the files |
|---|---|---|---|
| 0 | mild | 1-5 | 1-5 |
| 1 | moderate | 6-20 | 6-20 |
| 2 | severe | 21-50 | 21-42 |
| 3 | very_severe | over 50 | 51-65 |

**No "no acne" class was created.** The dataset contains no clear-skin photos.

Label checks:

- For all 1,457 images the level in the list file agrees with the Hayashi grade of its lesion
  count.
- For **42 images the grade in the file name (`levleN_...`) disagrees** with the list file
  (for example `levle1_344.jpg` is level 0 in the list, with 4 lesions). The list files are
  used; the file-name prefix is ignored. The prefix is also misspelt in the archive ("levle").
- 114 images have slightly different lesion counts in different fold files (for example 56,
  58, 62, 64 for one image). The level is the same in every fold. Lesion counts are therefore
  approximate and are not used for training.

## Counts after checking (fold 0, the split used for training)

Raw archive: 1,457 images (mild 513, moderate 633, severe 182, very severe 129).

| Check | Result |
|---|---|
| Damaged / unreadable images | 0 |
| Exact duplicate files (same bytes) | 30 removed (38 duplicate groups in the archive) |
| Same image under two different grades | 8 groups; both copies removed from use because one label must be wrong |
| Near-duplicate groups (picture fingerprint) | 28; kept in one split |
| Test-set look-alikes removed from training | 23 |
| Images smaller than 160 px on a side | 2 (`levle2_93.jpg`, `levle3_37.jpg`); kept |
| Image sizes | 143-5184 px wide, 155-3456 px high; median 3112 x 3456; 1,243 portrait, 214 landscape |

| Class | Usable images | Train | Validation | Test |
|---|---|---|---|---|
| mild | 490 | 331 | 57 | 102 |
| moderate | 597 | 406 | 70 | 121 |
| severe | 173 | 118 | 20 | 35 |
| very severe | 128 | 86 | 16 | 26 |
| **Total** | **1,388** | **941** | **163** | **284** |

The test images are the authors' official fold-0 test list (minus duplicates). Validation is
15% of the official training list. Class imbalance is 4.7 : 1 (moderate : very severe).

Saved files: `evaluation/acne/dataset/dataset_stats.json`, `class_distribution.png`,
`acne04_inspection.json`, `sample_images.jpg`. (`split.csv` is git-ignored because it holds
local paths.)

## Limitations (read before quoting any result)

1. **No patient identifiers.** Photos of one person cannot be kept in one split. The sample
   sheet shows what looks like the same patient several times, so test results are probably
   **optimistic**. Only exact and near-identical copies are separated.
2. **Side-view photos.** The authors describe photos taken at about 70 degrees (half face).
   The app asks for front photos. Expect weaker results on selfies. Not measured yet.
3. **Different photo sources by class.** Mild and moderate photos mostly look like clinic
   photos with a similar background and lighting; many very-severe photos look like web
   images with watermarks and different backgrounds. A model can partly learn the photo
   style instead of the acne. This is a visual observation from 24 sample images, not a
   measurement.
4. **No clear skin.** The model can never answer "no acne"; every face gets one of four grades.
   The app must not show a grade for clear skin (see below).
5. **Four classes, imbalanced**, with few severe (173) and very severe (128) images.
6. **Narrow population.** The sample images appear to be mostly East Asian patients; behaviour
   on other skin tones is unknown.
7. **Labels** come from lesion counting by the dataset authors (described in their paper). We
   have not independently verified them.

## Face detection on ACNE04 (why training uses whole photos)

The app's face detector (YuNet) finds a face in only **225 of 300 randomly chosen** ACNE04
images (75%). By grade: mild 74/98, moderate 117/141, severe 22/30, very severe 12/31 (39%).
Cropping only the detected faces would make "tightly cropped" correlate with mild grades,
which a model could learn. Training therefore uses the **whole photo**, squeezed to
224 x 224 (RGB, `cv2.INTER_AREA`), the same resize the app applies to its face crop.

Where the two still differ: the app crops a front face with a 15% margin before this resize;
ACNE04 photos include hair, neck and background. For detected faces the crop kept a median of
73% of the picture area, so the framing is similar but not identical. Whether this matters for
selfies can only be learned by testing on consented front photos.

The same settings are written to `preprocessing.json` / `metadata.json` with every trained
model, and the app **refuses** a model whose saved settings differ from its own.
