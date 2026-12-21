# Accuracy improvement plan (for approval, nothing downloaded or trained)

Research date: 21 December 2026. **Nothing here was downloaded, trained or paid for.**
"Verified" means the fact was read on the source page. "Self-reported" is a number the model author states
and we have not re-measured. "Estimate" is my own rough figure, not a measurement.

## 1. What is measurable today

| Characteristic | Today | Honest status |
|---|---|---|
| Skin type (oily / dry / normal / combination) | Photo model 41.7 % (Colab), 39.7 % (local); guessing "normal" scores 41 % | **Not detectable from our model.** Decided by the two-question quiz (self-reported) |
| Acne grade | 57.0 % on 284 ACNE04 photos (side-view close-ups, no clear skin) | Experimental, shown only after the user accepts it |
| Redness, shine, texture, brightness, under-eye | Pixel measurements per region | Real measurements, **not validated** against any expert label, so never called a finding |
| Dark spots, pores, fine lines, dark circles | Not measured | Not reported. No labelled data here to test any method |

Measured defect found this session: the forehead region polygon includes hair fringe (see overlay check), so
forehead numbers can include hair. This is fixable without any model (section 4, step 1).

## 2. Candidates (all verified from the source page unless marked)

| Candidate | Link | Licence / terms | Size and labels | Suitability | Limits |
|---|---|---|---|---|---|
| **ACNE04** (already used) | project docs: [ACNE04_DATASET.md](ACNE04_DATASET.md) | "Free for academic usage"; no licence file; no commercial use | 1,457 photos, 1.1 GB; 4 grades from lesion counts | Good for acne grade, academic project | Side-view close-ups, no clear skin, no skin-type labels, patient overlap likely |
| **SCIN** (Google) | [github.com/google-research-datasets/scin](https://github.com/google-research-datasets/scin) | Custom "SCIN Data Use" licence: share and adapt with attribution, no re-identification; model training not mentioned; "for health education and research" | 10,000+ images, 5,000+ contributors; download size not stated | Diverse skin tones (Fitzpatrick and Monk labels); conditions labelled by dermatologists (not oily/dry) | All body areas, not only faces; labels are retrospective, not diagnoses; face subset size unknown |
| **DDI** (Stanford) | [ddi-dataset.github.io](https://ddi-dataset.github.io/) | Personal non-commercial research agreement; no derivative works, no redistribution | 656 images, biopsy-proven | Not suited | Terms unclear for model training; body sites not stated |
| **MST-E** (Monk skin tone examples) | [paper](https://arxiv.org/abs/2305.09073) | Research and annotator training only; **not to be used to train ML models** | 1,515 images, 19 people | Excluded | Licence forbids training |
| **Kaggle: Facial Skin Analysis and Type Classification** | [kaggle.com/datasets/killa92/...](https://www.kaggle.com/datasets/killa92/facial-skin-analysis-and-type-classification) | Search snippet says Apache 2.0 and 4,093 images. **Unverified: the page needs a browser** | Snippet: severity ratings for acne, pores, oil. Provenance unknown | Possibly useful for pores / oil labels | Label source unknown; our earlier Kaggle skin-type set had 115 same-photo label conflicts |
| **Kaggle: Facial Skin (Acne, Pigmentation, Pores, Wrinkles)** | [kaggle.com/datasets/shijo96john/...](https://www.kaggle.com/datasets/shijo96john/facial-skin-acne-pigmentation-pores-wrinkles) | Snippet says Apache 2.0. **Unverified** | Folders by problem type; no oily/dry/normal | Possibly useful for pores, pigmentation | Uploader's licence claim is not the photo owners' consent; labels unverified |
| Roboflow Universe "face skin problems" sets | [example](https://universe.roboflow.com/dental-caries-mlx7r/face-skin-problems) | Per-project (one shows CC BY 4.0 in search result) | Object-detection boxes | Possible for lesion detection | Community labels; check each licence |

## 3. Pretrained models (card contents read; metrics are the authors' own)

| Model | Licence | What it is | Reported | Verdict |
|---|---|---|---|---|
| [dima806/skin_types_image_detection](https://huggingface.co/dima806/skin_types_image_detection) | Apache-2.0 | ViT-base, 85.8 M parameters, dry / normal / oily | Accuracy 0.6534 on 1,529 images (self-reported); training data not stated | **Not better evidence than ours**: about 65 % on probably noisy labels. Would need our own test |
| [anismizi/skin-type-classifier](https://huggingface.co/anismizi/skin-type-classifier) | MIT | ResNet50, dry / oily only | No numbers | Reject: no evidence, no normal class |
| [Hemg/Acne-classification](https://huggingface.co/Hemg/Acne-classification) | Apache-2.0 | ViT-base | 0.9796 on "an unknown dataset" | Reject: unverifiable number |
| [google/derm-foundation](https://huggingface.co/google/derm-foundation) | Health AI Developer Foundations terms (gated; I did not read the terms page) | Embedding model: 448 px image to 6,144 numbers, no prediction by itself | Authors report +10-15 % over a standard backbone for linear classifiers (self-reported) | Worth testing only for acne / redness with a small classifier. Trained on dermatology photos, not selfies. Needs terms read first |

Conclusion: **no public pretrained model gives a trustworthy oily / dry / normal answer.** The best public number
(65 %) is near the ceiling that noisy labels allow.

## 4. Simplest approach I recommend

1. **No training, OpenCV only (about a day of work).** Intersect each region with a skin-colour mask so hair,
   eyebrows and teeth are excluded; keep all numbers as measurements. Add a test with synthetic images.
2. **Skin type: keep the questionnaire.** Do not spend time on a skin-type photo model. Evidence: our model
   about 40 %, best public about 65 % self-reported, labels noisy.
3. **Acne: one cheap experiment, with approval.** Run the already prepared Acne V2 notebook (validation-only
   comparison, free Colab) and, separately, test Derm Foundation embeddings + logistic regression on the same
   ACNE04 split. Adopt a change only if it beats 57.0 % on the same 284 test photos by more than the +/- 6
   point noise, and still say "experimental".
4. **Validate redness, shine, pores, texture only with expert labels.** Needs about 100-200 consented front-face
   photos rated by a dermatologist. Without that these stay "measurements", never "findings".
5. **Clear-skin and front-face acne data** is the real gap. SCIN could supply face crops after filtering
   `HEAD_OR_NECK`, but its licence does not mention model training and its size is unstated; ask Google or read
   the FAQ page (it returned an error for me) before using it.

## 5. Resources, time and cost (estimates, not measurements)

| Step | Resource | Estimated time | Cost |
|---|---|---|---|
| 1 skin-mask fix | This computer | hours | free |
| 3 Acne V2 notebook | Free Colab T4 GPU (session limits apply) | 10-40 min per run | free |
| 3 Derm Foundation embeddings | Free Colab T4; 1,457 images | roughly 10-30 min | free (model is gated; needs your Hugging Face login and acceptance of its terms) |
| 4 expert labels | A dermatologist's time | unknown | unknown, depends on the expert |
| Downloads | ACNE04 already on disk; SCIN size unstated | unknown | free |

No paid service is needed for steps 1-3. I will not guarantee any accuracy figure; every result will be reported
on the held-out test photos with its uncertainty.

## 6. Decisions I need from you

1. Approve step 1 (skin-colour mask, no downloads)? 
2. Approve step 3 (Colab experiments on data you already have)?
3. May I read the Derm Foundation terms and, if acceptable, you log in to Hugging Face to accept them?
4. Do you have access to a dermatologist for step 4? If not, those characteristics stay unreported.
