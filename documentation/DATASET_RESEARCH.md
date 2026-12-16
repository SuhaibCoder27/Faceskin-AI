# Dataset research

Checked on 15 December 2026. **ACNE04 was downloaded afterwards and counted; see [ACNE04_DATASET.md](ACNE04_DATASET.md). Nothing else has been downloaded.** Other numbers below are as
published by the source. Licences on upload sites are the
uploader's claim.

## Summary

| Need | Best option | Can we use it? |
|---|---|---|
| Acne severity | ACNE04, official source | Yes, for academic work |
| Skin type | No well-documented public set was found | Only with stated limits, or collect our own |
| Glycaemic index | No source with clear permission was found | Not used |

## Acne: ACNE04

| Item | Finding |
|---|---|
| Original source | Wu et al., "Joint Acne Image Grading and Counting via Label Distribution Learning", ICCV 2019 ([paper](https://openaccess.thecvf.com/content_ICCV_2019/papers/Wu_Joint_Acne_Image_Grading_and_Counting_via_Label_Distribution_Learning_ICCV_2019_paper.pdf), [repository](https://github.com/xpwu95/LDL)) |
| Terms | The repository says it is free for academic use; contact the author for other uses. It has no licence file. |
| Download | [Authors' Google Drive folder](https://drive.google.com/drive/folders/18yJcHXhzOv7H89t-Lda6phheAicLqMuZ) with `Classification.tar` (about 1.1 GB) and `Detection.tar` (size not checked). A Baidu link is also given. |
| Images | 1,457, with 18,983 lesion boxes |
| Labels | Hayashi grade from the lesion count: mild 1-5, moderate 6-20, severe 21-50, very severe over 50 |
| Annotation | Described in the paper; a medical grading criterion is used |
| Photos | Patients, with consent, taken at about 70 degrees from the front (half face) |

| Grade | Train | Test | Total |
|---|---|---|---|
| Mild | 410 | 103 | 513 |
| Moderate | 506 | 127 | 633 |
| Severe | 146 | 36 | 182 |
| Very severe | 103 | 26 | 129 |
| **All** | **1,165** | **292** | **1,457** |

**Suitability and limits**

- The only option found with real severity labels.
- Imbalanced: about 5 moderate images for every very severe one.
- No clear-skin images, so the model cannot say "no acne".
- No patient identifiers are mentioned, so photos of one person may be in both train and test.
- Our app takes front photos; ACNE04 photos are side views. Expect weaker results on selfies.
- The paper reports 84.11% accuracy with its own method and 5-fold testing. That is **their**
  result, not ours.
- The label files were checked after download: `name level lesion_count`, five official folds.
  See ACNE04_DATASET.md for the counted numbers (the table above is the published one).
- Copies on Kaggle and similar sites show differing licences. Use the official source.

## Skin type: oily, dry, normal

| Dataset | Size | Licence claimed | Who labelled it | Verdict |
|---|---|---|---|---|
| [shakyadissanayake / Oily, Dry and Normal Skin Types](https://www.kaggle.com/datasets/shakyadissanayake/oily-dry-and-normal-skin-types-dataset) | 3,153 files, 136.6 MB | Apache 2.0 | Not stated (source and method left blank) | Usable for a student prototype, with that limit written in the report |
| [manithj / Oily and Dry Skin](https://www.kaggle.com/datasets/manithj/oily-and-dry-skin-dataset) | 3,152 files, about 120 MB; three classes including normal | Apache 2.0 | Not stated | Probably related to the one above (not confirmed). Do not combine without the duplicate check |
| [killa92 / Facial Skin Analysis and Type](https://www.kaggle.com/datasets/killa92/facial-skin-analysis-and-type-classification) | 4,093 images, about 171 MB | Apache 2.0 | Exported from Roboflow; method not stated | Possible second choice |
| Saiwaeo et al. 2023, Heliyon ([paper](https://doi.org/10.1016/j.heliyon.2023.e21176)) | 60 subjects | Data not shared | Dermatologist | **Not available.** The authors do not have permission to share the data |

Also seen and not chosen: Hugging Face `akage99/skin_type_classification` (licence not
stated), Kaggle four-type and synthetic sets (different classes, very large, or not real
photos). Per-class counts of the Kaggle sets are shown only after download.

**Recommendation.** For a working demonstration, use the first set and say clearly that its
labels are undocumented. For a result worth reporting, collect consented photos labelled by
a dermatologist and use them as a separate test set.

## DermNet

DermNet is organised by disease name, not severity. It is **not** used for severity grades.

## Glycaemic index (for glycaemic load)

| Source | Finding |
|---|---|
| Atkinson et al. 2021, International tables of GI and GL values ([DOI](https://doi.org/10.1093/ajcn/nqab233)) | The article is not listed as open access and no reuse licence was found |
| [glycemicindex.com](https://glycemicindex.com/copyright-and-permission/) | Content is copyright of the University of Sydney. The page allows sharing GI News material with a notice, but does not grant use of the database values. Ask `glycemic.index@gmail.com` |
| INDB, USDA SR Legacy | Contain no GI values |

So the app shows **GL unavailable**. If permission is obtained, add rows to
`data/gi_values.csv`:

```
food_code,gi,source,licence
```

GL is then computed only for foods that have a value with both a source and a licence note,
and a carbohydrate amount for a named serving: `GL = GI x available carbohydrate / 100`.
For USDA foods, fibre is subtracted first. For INDB foods, we **assume** its carbohydrate
figure is available carbohydrate; confirm this before reporting GL values.
