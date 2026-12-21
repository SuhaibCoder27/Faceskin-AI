# Google Derm Foundation: licence and usage review (read only, nothing accepted or downloaded)

Pages read on 2026-12-21: the HAI-DEF terms of use (last modified 15 Nov 2024), the Derm Foundation page and the
Hugging Face model page. The Prohibited Use Policy was NOT read.

| Question | Finding |
|---|---|
| Licence | Weights: "Health AI Developer Foundations Terms of Use". Code: Apache 2.0. |
| Student / academic use | No clause excludes it and none grants it explicitly. The page says any use case is allowed if it follows the terms. Confirm with Google if it matters. |
| Training a classifier on embeddings | Allowed. The page describes exactly this. Embeddings are "Outputs", not model derivatives. |
| Fine-tuning the model | Allowed, but the result is a "Model Derivative" and sharing it carries conditions (pass on the use restrictions, include the terms and notices). |
| Access | Gated on Hugging Face: log in and click accept. "Processed immediately", so not a manual approval. Only the user can accept. |
| Input / output | 448 x 448 PNG in; 6,144-number embedding out. No predictions by itself. |
| Size / hardware | Not stated on any page. Architecture BiT-M ResNet101x3 (TF-Keras). |
| Clinical use | Terms define "clinical use" and forbid uses that make Google a medical-device manufacturer, plus the Prohibited Use Policy (unread). Fine for a non-clinical awareness project. |
| ACNE04 | Nothing on the pages mentions it or restricts third-party datasets. ACNE04's own academic-use terms still apply. |
| Status | Page marks the model "legacy" and points to a newer biomedical embedding model. |
| Training data | US, Colombia and Australia tele-dermatology images; may not generalise to other populations. |

## Recommendation
Worth one cheap, optional Colab experiment later: embed ACNE04 (about 1,457 photos) and train a small head. Do it only if
the user (a) accepts the terms themselves on Hugging Face, (b) approves the download (size unknown), and (c) accepts
that results are no more trustworthy than ACNE04's labels (no patient IDs, so likely optimistic). Do not add it to the
app until it beats V1 on the paired test described in `ACNE_V2_COLAB_INSTRUCTIONS.md`. Derm Foundation cannot fix skin
type: it was not trained on oily/dry labels and no labelled, licence-clean skin-type dataset has been found.

## Skin type
Keep the questionnaire as the source of truth. The local model (about 40 %, no better than guessing the most common
class) is shown only as an unconfirmed suggestion. Image measures (for example T-zone versus cheek shine) may be shown
as information but must not be turned into a skin-type label until validated against labelled data.
