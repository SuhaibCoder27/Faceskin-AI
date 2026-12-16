# Project guide and viva notes

## How one photo moves through the system

| Step | What happens | File |
|---|---|---|
| 1 | Consent is checked; file type and size are validated; the photo is decoded in memory | `app.py`, `modules/image_loader.py` |
| 2 | The OpenCV DNN detector (YuNet) finds faces; exactly one is required | `modules/face_detection.py` |
| 3 | Face size and head turn are checked | `modules/pipeline.py` |
| 4 | Blur (variance of Laplacian) and brightness are checked | `modules/image_quality.py` |
| 5 | The face is rotated so the eyes are level, cropped and resized to 512 px wide | `modules/face_detection.py` |
| 6 | MediaPipe finds 478 landmarks | `modules/face_landmarks.py` |
| 7 | Landmarks outline forehead, cheeks, nose and chin | `modules/face_regions.py` |
| 8 | Colour and texture are measured in each region; unreliable regions get a warning | `modules/feature_extraction.py`, `reliability.py` |
| 9 | CNNs predict skin type and acne grade, if trained | `modules/preprocessing.py`, `classifier_base.py` |
| 10 | Rules build the recommendations; ReportLab makes the PDF | `modules/skincare.py`, `diet.py`, ... |

## Ideas to explain simply

- **Variance of Laplacian:** the Laplacian highlights edges. A sharp photo has strong edges,
  so the values vary a lot. A blurry photo gives a small variance.
- **CLAHE:** improves contrast in small tiles of the lightness channel, with a limit so
  noise is not over-amplified. Colour channels are unchanged.
- **HSV and LAB:** they separate colour from brightness. The a* channel of LAB runs from
  green to red, so it is used for redness.
- **LBP:** each pixel is compared with its 8 neighbours to make an 8-bit code describing the
  local texture.
- **Transfer learning:** start from a network trained on ImageNet, replace the last layer,
  train it, then fine-tune the last 30 layers with a very small learning rate.
- **MobileNetV2:** small and fast, using depthwise separable convolutions.
- **EfficientNetB0:** scales depth, width and resolution together.
- **Class weights:** mistakes on rare classes count more, so the model does not ignore them.
- **Temperature scaling:** one number that softens over-confident percentages.
- **Macro F1:** the average F1 of all classes, each counting equally.
- **Precision / recall / F1:** of those predicted as a class, how many were right / of those
  really in the class, how many were found / the balance of the two.
- **Data leakage:** the same person or picture in both training and testing, which makes
  accuracy look better than it is.

## Likely questions

**Why not Haar cascade?** The DNN detector copes better with angles and lighting and also
gives eye and nose points used for alignment.

**What is your accuracy?** Acne severity: 57.0 % on 284 ACNE04 test photos (four grades). Skin type:
41.7 % on 156 test photos (three classes), while always saying "normal" scores 41.0 %, so the skin type
model did not learn anything useful.

**Why is the skin type model so weak?** The dataset's labels are of unknown origin: the same photo
appears under different classes, and some pictures are adverts or graphics. After removing the altered
copies only 725 training photos remained. Also, oiliness changes during the day and with lighting. The
app therefore shows the result as uncertain and uses the person's own answer.

**Why did you report a bad result?** It is what was measured. The test set was used once for the
result, and the threshold was not lowered to make the model look useful.

**What is data leakage and did you find any?** Yes: the download's own train and test folders shared
33 source photos. We grouped all versions of a photo before splitting.

**What would improve it?** Consented photos labelled by a dermatologist, taken in controlled light,
with person IDs.

**Does redness mean the user has a disease?** No. It is a pixel measurement that depends on
lighting, camera and natural skin colour.

**How is allergy safety handled?** Allergens are derived from recipe ingredients. Foods
containing a chosen allergen are removed, and when the user has any allergy, foods with
uncertain ingredients are removed too. It cannot detect cross-contamination.

**Where is the glycaemic load?** INDB and USDA SR Legacy have no GI values, and we found no
GI table we are clearly allowed to use, so the app says "unavailable". The formula is
ready: GL = GI x available carbohydrate in a serving / 100.

**How do predictions affect the diet?** A confident or self-reported acne grade lists foods
with less free sugar first. This is a cautious rule pending expert validation, not a
treatment. Skin type does not change the diet, and exercise never uses the photo.

**What if the model files are wrong?** The app checks input size, number of outputs and class
names. If anything differs, it says the model could not be loaded.

**Why no "no acne" result?** ACNE04 has no clear-skin photos.

**Where is the database?** The food table is loaded into SQLite and queried by diet type.
No personal data is stored.

**What does this add to the base paper?** Lao et al. recommend recipes from facial health.
This project adds region-wise OpenCV analysis, skin type and acne grading, skincare,
Indian foods, exercise and lifestyle guidance.

## Differences from the Review 2 design (tell your guide)

1. Low glycaemic load filtering is not active, because the two food datasets have no GL values.
2. DermNet cannot train acne severity (no severity labels); ACNE04 is used, with its four grades.
3. The skin type CNN uses the face image only. HSV and texture values are shown separately
   and are not fed into the network.
4. Added beyond Review 2: exercise, lifestyle, BMI and Tamil menus.


## Added on 15 December 2026 (explain simply in the viva)

- **Re-scoring:** I ran the saved model again on the same 284 test photos with separate code. All predictions
  matched Colab, so the file is the model that was trained. That only checks the classifier; it does not say the
  whole app is 57 % accurate on real faces.
- **Model versions:** the working model is "Acne Model V1". A frozen copy with checksums is in `models/archive/`.
  Experiments never overwrite it.
- **Why only 57 %:** neighbouring grades look alike (94 % of answers are within one grade), the dataset is small
  and labelled by lesion counts, and photos are side views. See ACNE_MODEL_IMPROVEMENT.md.
- **Safety:** the acne grade is an experimental suggestion. The user must accept it before it changes any
  advice; they can reject it or type their own answer. Clear skin is never called mild.
- **Face too small:** photos need a face at least 180 px wide; otherwise texture measurements are meaningless. The
  message now shows the measured size.
