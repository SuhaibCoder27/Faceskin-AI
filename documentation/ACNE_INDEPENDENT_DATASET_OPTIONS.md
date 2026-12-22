# Independent acne dataset options

Updated 23 December 2026 after reading the two source pages. **Nothing was downloaded and no terms were accepted.**
The ACNE04 test set and the FinalTest notebook are not used. Page text was read through a web-fetch helper, so
anything marked "not stated" means the page text the helper could read did not say it (pages that load their file lists by script can hide details).

## Result

**Neither source can be used for an independent V1 / V2 comparison as it stands.** Mendeley's essential facts could not be read from the page, and AcneSCU has no severity grade.
Recommendation at the end.

## 1. Mendeley: "Multi-Class Skin Disease Image Dataset with Severity Levels"

Source: <https://data.mendeley.com/datasets/6sjcrtg54p> (version 3, DOI 10.17632/6sjcrtg54p.3).

| Item | What the page says |
|---|---|
| Authors / institution | Afza Mehak Ansari, Laiba Shakeel, Syed Muhammad Bin Qasim, Misbah Parveen; Bahria University, Islamabad |
| Published | 8 May 2026, version 3 |
| Licence | **CC BY 4.0**. The description adds "intended strictly for academic and research purposes" and "does not replace professional medical diagnosis". The site footer reserves text-and-data-mining and AI-training rights for the *site's own* content and says Creative Commons terms apply to open-access content; whether that affects training a model is a legal question for you or your guide, not settled here |
| Content | Acne and eczema, each in three severity levels (Mild, Moderate, Severe), plus Normal skin and a miscellaneous class named "Xyz"; class-wise folders |
| Number of photographs | **Not stated** (not readable) |
| Download size / file list | **Not stated** (Files section empty in the page text; a "Download All" button exists) |
| Download link | Landing page only; no direct link stated |
| Image quality, face or body, front or side | **Not stated** |
| Who graded severity and how | **Not stated** |
| Skin tones | **Not stated** |
| Clear skin | A "Normal skin" class exists |
| Overlap with ACNE04 | **Unknown.** Not mentioned; cannot be checked without the files |

Fit with our four grades: **poor.** It has three levels (no "very severe"), the acne and eczema classes appear to be mixed, and without a stated grading method
a "Severe" label cannot be assumed to mean ACNE04's "severe" (21 to 50 lesions). It might still be useful for one coarse, separate check: does the face
pipeline cope with normal-skin photos and do clear photos get withheld, **if** the images turn out to be faces. That is not yet known.

## 2. AcneSCU

Sources: GitHub <https://github.com/pingguokiller/acnedetection> (README, LICENSE) and the paper
<https://arxiv.org/abs/2207.03674> ("Learning High-quality Proposals for Acne Detection"; the README cites the journal version "SA-RPN", IEEE JBHI 2023, DOI 10.1109/JBHI.2023.3304727).
The paper's last part was only summarised by the helper, so facts resting on it are marked.

| Item | What the sources say |
|---|---|
| Authors / institution | Jianwei Zhang, Lei Zhang, Junyou Wang, Xin Wei, Jiaqi Li, Xian Jiang, Dan Du; College of Computer Science and Department of Dermatology, West China Hospital, Sichuan University |
| Access | README: "could be accessed via connection to jiangxian@scu.edu.cn". **No download link, no form.** (The arXiv abstract says the dataset is in the repository; the README says to email.) Emailing the authors is your decision; I have not contacted anyone |
| Licence | Code: Apache 2.0. Data: "can only be used for non-commercial use"; commercial use needs the authors' permission; cite the paper. No separate dataset licence text. Non-commercial is not the same as a stated academic permission: ask the authors to confirm |
| Number of photographs | **276** facial images (about 248 train, 28 test in the paper); number of people not stated, "some persons may exist in more than one image" |
| Download size | Not stated. Images are very large (3128x4171 to 3456x5184 px), so expect gigabytes |
| Device and view | Shot with the VISIA complexion analysis system. Front, side or mixed views: **not stated** in the verified text (a summary of the unread tail mentions front-view images; unverified) |
| Annotations | 31,777 instance-segmentation lesion annotations in 10 categories: open comedone, closed comedone, papule, pustule, nodule, atrophic scar, hypertrophic scar, melasma, nevus, other. Six dermatologists annotated, verified 6 times |
| Severity grade | **None stated** (no Hayashi, GAGS or IGA grade) |
| Skin tones | Not stated |
| Clear skin | Not stated |
| Consent / ethics | Not stated |
| Overlap with ACNE04 | Not stated. The paper uses both datasets in separate experiments and does not say they are disjoint, but it does not say they share photos either |

### Can AcneSCU lesion counts be mapped to the ACNE04 grades?

**Not reliably.** Reasons:

1. ACNE04's grade is the Hayashi count (mild 1 to 5, moderate 6 to 20, severe 21 to 50, very severe over 50), and ACNE04's own counts are approximate (114 images have different counts in different fold files, see [ACNE04_DATASET.md](ACNE04_DATASET.md)).
2. AcneSCU labels 10 kinds of mark. Scars, melasma and naevi are not acne lesions, and whether comedones count towards a Hayashi grade, and whether counting is per half-face or whole face, is a clinical rule that neither source states. Each choice moves images between grades.
3. The thresholds are lesion counts, so any difference in what an annotator draws as one lesion (merged papules, tiny pustules) changes the grade near the borders. The grade would be our invention, not a clinician's rating.
4. A fair check would first need a dermatologist to grade a sample of AcneSCU photos directly with the Hayashi rule and show the count-derived grades agree. That has not been done.

Use at most as a **pilot** after that agreement check, never for approving a replacement.

## Recommendation

* **No dataset is recommended for the V1 versus V2 decision today.** Do not spend effort on either source for severe-recall evidence: Mendeley has no usable grades that we know of, AcneSCU has no grades.
* **Most suitable path remains the small consented set** in [ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md](ACNE_V2_INDEPENDENT_EVALUATION_PLAN.md): front-facing phone photos like the real use, dermatologist (or double-counted) grades on the ACNE04 scale, no overlap with ACNE04 by construction.
* Cheap next steps that need your approval: (a) you open the Mendeley Files tab in a browser and tell me the image count, size and sample of images, or approve me fetching its public metadata endpoint (a read, not a download); (b) you decide whether to email the AcneSCU authors to ask about grades, permission wording and subject overlap.
* If Mendeley turns out to be face photographs with a documented grading method, use it only for the coarse normal-skin and mild/moderate/severe sanity check, separately from the four-grade comparison.

Earlier research (Roboflow copies of ACNE04, Acne04-v2, SCIN, DDI) is unchanged: ACNE04 copies overlap; SCIN has skin-tone coverage but no acne grades. See [DATASET_RESEARCH.md](DATASET_RESEARCH.md).
