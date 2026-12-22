# Independent acne dataset options (research only, 22 December 2026)

**Nothing was downloaded.** Facts below come from web search snippets and are **not verified on the source pages**; licence, size and
download size must be confirmed on the page before you approve anything. The ACNE04 test set and the FinalTest notebook are not used.

## Result in one line

**No public dataset was found that meets all of your conditions** (front-facing, reliable four-level severity labels, diverse skin tones,
clear permission, no ACNE04 overlap). The realistic options are partial matches.

## What was found

| Option | What it is | Licence / permission | Size | Fit and problems |
|---|---|---|---|---|
| ACNE04 copies on Roboflow Universe (many) | User uploads of ACNE04 as lesion boxes | Mostly CC BY 4.0 or none stated, but they are copies of ACNE04 (academic use only) | n/a | **Rejected: same photos as our training data** |
| Acne04-v2 ([GitHub AIpourlapeau/acne04v2](https://github.com/AIpourlapeau/acne04v2)) | Re-annotation of ACNE04 | Not checked | n/a | **Rejected: derived from ACNE04, overlap** |
| AcneSCU ([paper](https://arxiv.org/pdf/2207.03674); code at the GitHub repo named in the paper, not opened) | 276 VISIA clinic images, 31,777 lesion masks, 10 lesion types, dermatologist labelled | Not checked | 276 images | Lesion detection, **no severity grade** in what was found; clinic imaging; mostly one population. Would need a lesion-count-to-grade rule that we would be inventing |
| [Mendeley "Multi-Class Skin Disease Image Dataset with Severity Levels"](https://data.mendeley.com/datasets/6sjcrtg54p) | Acne and eczema images in three severity levels (mild, moderate, severe) plus normal skin | Page says "strictly academic and research"; licence name **not confirmed** | **not confirmed** | Three levels, not our four (no very severe); unknown whether faces, who graded, or how. Worth opening the page to check; cannot be trusted yet |
| [SCIN, Google](https://github.com/google-research-datasets/scin) | About 10,000 community-contributed skin images, dermatologist condition labels, estimated Fitzpatrick and Monk skin tone | "SCIN Data Use License" (a mirror claims CC BY 4.0; the official terms govern) | about 10,000 images in total; acne count **unknown** | Best skin-tone coverage, but general conditions with no acne grade, many body areas, amateur photos. Useful for skin-tone checks of the face pipeline, not for grading |
| DDI, Fitzpatrick17k | General dermatology with Fitzpatrick labels | Not checked | DDI 656 images | Not acne-specific, no grades; Fitzpatrick17k has noisy labels |

## Honest recommendation

1. A ready-made independent acne-grade set that fits is **not available** from this research, so the simplest honest test is still the small
   consented set in [ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md](ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md) (about 120 graded photos), perhaps 30 to 40 photos if you only compare V1 and V2 on severe.
2. If you are willing, I can open the Mendeley page and the AcneSCU repository to read the licence, file list and download size. That is a read, not a download.
3. Any dataset must also be checked for overlap with ACNE04 (image fingerprints, as `training/dataset_tools.py` already does).

## Sources

* [ACNE04 paper](https://openaccess.thecvf.com/content_ICCV_2019/papers/Wu_Joint_Acne_Image_Grading_and_Counting_via_Label_Distribution_Learning_ICCV_2019_paper.pdf)
* [Learning High-quality Proposals for Acne Detection (AcneSCU)](https://arxiv.org/pdf/2207.03674)
* [Mendeley severity dataset](https://data.mendeley.com/datasets/6sjcrtg54p)
* [SCIN repository](https://github.com/google-research-datasets/scin), [SCIN paper](https://arxiv.org/pdf/2402.18545), [SCIN FAQ](https://research.google.com/scin/faq)
* [Roboflow acne04 example (CC BY 4.0 listed)](https://universe.roboflow.com/acnow/acne04-rro3y)
