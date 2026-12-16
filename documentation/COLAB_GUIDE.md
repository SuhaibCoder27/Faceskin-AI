# Training on Google Colab

**Status:** the acne notebook (section A) has been run on Colab and its model is in the app. The skin
type notebook (section B) has **not** been run on Colab; it was run here in test mode on random-noise
pictures, which checks the code only.

Do not share the Drive folder: ACNE04 photos show real patients and are for academic use only.

## A. Acne severity (EfficientNetB0 on ACNE04)

Everything you need is already collected in one folder on this computer:

`%USERPROFILE%\FaceSkin_Colab_Upload\`

| File | Size | What it is |
|---|---|---|
| `Classification.tar` | 1.08 GB | the official ACNE04 archive (do **not** unzip it) |
| `faceskin_colab.zip` | 0.2 MB | the project's code (no photos); do **not** unzip it |
| `FaceSkin_Acne_Severity_Training.ipynb` | small | **the notebook to open** |
| `FaceSkin_Skin_Type_Training.ipynb` | small | not needed now |

(If you ever need to rebuild the folder:
`%USERPROFILE%\faceskin-venv\Scripts\python.exe scripts\make_colab_bundle.py --stage %USERPROFILE%\FaceSkin_Colab_Upload`.
The tar is not rebuilt; keep it.)

### Steps

1. Go to <https://drive.google.com> (your Google account). Click **New > New folder**, name it
   exactly `FaceSkin` (in **My Drive**, not inside another folder).
2. Open `FaceSkin` and upload `Classification.tar` and `faceskin_colab.zip` (drag and drop). The tar
   takes a while; wait until Drive says the upload is complete. You need about 1.2 GB free in Drive.
3. Go to <https://colab.research.google.com>. **File > Upload notebook** and choose
   `FaceSkin_Acne_Severity_Training.ipynb`.
4. **Runtime > Change runtime type > Hardware accelerator: T4 GPU > Save.**
   (A free account may not always get a GPU. If so, try later; do not train on CPU.)
5. **Runtime > Run all**, or run the cells one by one from the top.
   - Cell "Mount Google Drive": a pop-up asks permission. Allow it.
   - The install cell may ask to **restart the session**. Do it, then **Run all** again.
   - **Section 6 (label check): read the output.** These are the **raw** official list sizes before cleaning:
     `NNEW_trainval_0.txt 1165 images` and `NNEW_test_0.txt 292 images`, levels 0-3 only. If not, stop.
     Section 7 then removes 69 images (30 exact duplicates, 16 from 8 conflicting-grade groups, 23 training
     look-alikes of test images) leaving the **cleaned** 1,388. See TRAINING_AUDIT.md.
   - Section 7 is slow (large photos are decoded and resized; it took 13.5 minutes on this laptop, Colab time not measured). Wait for it. Expect these counts:
     mild 490, moderate 597, severe 173, very severe 128; train 941, validation 163, test 284. A check cell prints the
     cleaned sizes and warns if they differ.
   - Section 9 trains. With a T4 expect roughly 10-30 minutes (an estimate, not measured).
   - Section 10 evaluates the untouched test set. **Run it once**; do not change settings
     because of the test numbers.
   - Section 11 checks the exported files and writes `acne_results.zip` into your `FaceSkin` folder.
6. Download `acne_results.zip` from Drive and unzip it **inside the project folder**
   (it creates `models/acne/` and `evaluation/acne/`). Then tell me; I will run the integration
   and evaluation checks and fill in the real numbers.

### If Colab disconnects

Reconnect to a GPU, then **Run all** again. Progress is saved on Drive after every epoch
(`FaceSkin/acne_training_state`) and training continues from the last finished epoch. Limits:
the optimiser's momentum starts fresh and the early-stopping counter restarts. If you change the
data or any setting, the saved progress is ignored automatically and training starts over. To
force a fresh start, delete the `acne_training_state` folder in Drive.

### What the notebook does

- Official fold 0 train/test lists. Test images are never used for training or choosing settings.
- Removes exact duplicates and images that appear under two grades; keeps near-identical pictures together.
- Class weights for imbalance (about 4.7 : 1). Augmentation (flip, small rotation, zoom,
  contrast, brightness) happens only inside the training model, never on validation or test.
- Stage 1: new last layer only (up to 20 epochs). Stage 2: last 30 layers fine-tuned at a small
  step size (up to 15 epochs).
- Best-epoch checkpoint on validation loss, early stopping (patience 6), learning-rate
  reduction.
- Temperature calibration on validation images, so the confidence is not over-confident.
- Exports `model.keras`, `class_labels.json`, `metadata.json` and `preprocessing.json`, then
  reloads them and checks input size, class order and preprocessing before saving.
- Saves accuracy, per-class precision/recall/F1, macro F1, confusion matrix, loss and
  accuracy curves, a CSV of every test prediction and a sheet of the most confident mistakes.

## Problems

| Problem | What to do |
|---|---|
| "No GPU" | Change the runtime type; free GPUs are not always available |
| Colab asks to restart after installing | Restart and run from the top |
| "Dataset archive not found" | The tar must be directly inside `My Drive/FaceSkin` and named `Classification.tar` |
| "Not enough data" | Check the label check in section 6 |
| App says "model could not be loaded" | Library versions differ from `requirements.txt`; see the console message |
| Out of memory | Set `BATCH_SIZE = 16` in the Settings cell and run again |


## B. Skin type (MobileNetV2): exact steps

**1. The clean dataset is already made** (`skin_type.zip`, about 37 MB, 1,037 photos). Expected counts:

| Split | dry | normal | oily | total |
|---|---|---|---|---|
| train | 214 | 297 | 214 | 725 |
| validation | 46 | 64 | 46 | 156 |
| test | 46 | 64 | 46 | 156 |

**2. Upload folder** `%USERPROFILE%\FaceSkin_Colab_Upload`:

| File | What to do |
|---|---|
| `skin_type.zip` | upload to Drive; do not unzip |
| `faceskin_colab.zip` | upload to Drive, **replacing** the older copy; do not unzip |
| `FaceSkin_Skin_Type_Training.ipynb` | open in Colab |

The acne files in that folder (`Classification.tar`, the acne notebook) are not needed now.

**3. Google Drive:** go to <https://drive.google.com>, open the folder `FaceSkin` directly inside
**My Drive** (create it if missing), and drag in `skin_type.zip` and `faceskin_colab.zip`. If Drive asks
about an existing file, choose **Update existing file**. Wait until the upload finishes. Do not share the
folder.

**4. Colab:** <https://colab.research.google.com> > **File > Upload notebook** >
`FaceSkin_Skin_Type_Training.ipynb`. Then **Runtime > Change runtime type > T4 GPU > Save**, then
**Runtime > Run all**. Allow the Drive pop-up. If asked to restart the session, restart and **Run all**
again. The notebook stops if there is no GPU; do not train on the laptop.

**5. Check while it runs:**
- Section 7 prints `expected split` and `actual split`; they must match. Face crops should be about 607 of 725
  (train), 133 of 156 (validation) and 125 of 156 (test); the rest are used whole.
- Section 8: look at the sample pictures and labels.
- Section 9: trains. Progress is saved in `FaceSkin/skin_type_training_state`; after a disconnect,
  **Run all** again. Delete that folder to force a fresh start.
- Section 10: evaluates the test set and calibration. **Run once**; do not change settings because
  of the test numbers.

**6. Bring it back:** download `skin_type_results.zip` from Drive, unzip it **inside the project
folder** (creates `models/skin_type/` and `evaluation/skin_type/`), and restart the app.

**What the notebook does:** splits 70/15/15 by group with seed 42; crops the face with the same
function the app uses; ImageNet MobileNetV2; class weights; augmentation inside the model (training
only); stage 1 trains the new layer (up to 20 epochs), stage 2 fine-tunes the last 30 layers at 1e-5
(up to 15 epochs); best epoch by validation loss; early stopping; learning-rate reduction;
temperature calibration on validation; one test evaluation; export of `model.keras`, `metadata.json`,
`class_labels.json`, `preprocessing.json`.

Caveat: brightness and contrast augmentation can blur shine, one cue that separates oily from normal.

## C. Acne Model V2 experiments (optional, after V1 is fully documented)

`training/FaceSkin_Acne_V2_Training.ipynb` uses the same Drive files as section A (`Classification.tar`, `faceskin_colab.zip`). It runs ten single-change experiments with three seeds on a GPU (roughly an hour; use `SEEDS = (42,)` for a first look), compares them on **validation data only**, and exports one chosen candidate to `acne_v2_candidate` in Drive without touching V1. It has no test-set cell on purpose; see [ACNE_MODEL_IMPROVEMENT.md](ACNE_MODEL_IMPROVEMENT.md). It has not been run on Colab; its code is covered by small automated tests on random data.
