# Data used by the project

ACNE04 has been downloaded and checked (see [ACNE04_DATASET.md](ACNE04_DATASET.md)); it is not committed to git. No skin type dataset has been downloaded. Details and licences of candidates are in
[DATASET_RESEARCH.md](DATASET_RESEARCH.md). Get your guide's approval before using one.

| Purpose | Choice | State |
|---|---|---|
| Acne severity | ACNE04 (official source, academic use) | **Downloaded and checked** (1,457 images, 1,388 usable); not yet trained |
| Skin type | Candidate: Kaggle shakyadissanayake set; labels undocumented ([SKIN_TYPE_DATASET.md](SKIN_TYPE_DATASET.md)) | Not downloaded; awaiting your approval |
| Food | Indian Nutrient Databank and USDA SR Legacy | In `data/food_data.csv` |
| Glycaemic index | No permitted source found | `data/gi_values.csv` is empty |

## Checking a dataset before training

```
python scripts/prepare_dataset.py acne --data datasets/acne
python scripts/prepare_dataset.py skin_type --data datasets/skin_type
```

At least 10 images per class are needed for training to run. That only tests the code; useful
results need hundreds per class with varied skin tones and lighting.

## Avoiding data leakage

If you know which photos show the same person, add `datasets/<name>/subjects.csv`:

```
file,subject
mild/img001.jpg,person01
mild/img002.jpg,person01
```

(For ACNE04 use just the file name in the `file` column.) All photos of one person then stay
in one split. Exact copies are removed and near-identical pictures are kept together.

## Food data

`scripts/build_food_data.py` downloads INDB and USDA SR Legacy into `datasets/food/` and
rebuilds `data/food_data.csv`. To add a dish, add its INDB food code to `data/dishes.json`
and run the script again.
