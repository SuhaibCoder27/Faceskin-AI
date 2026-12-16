# Real-world testing

**Honest scope.** Only one licensed face photo exists in this project (NASA portrait, public domain,
`tests/fixtures/astronaut.png`). Everything below that is "simulated" was made by software from that one photo.
That checks that the rules fire; it does **not** show how the app behaves for real people. No consented photos of
glasses, masks, different skin tones, webcams or multiple lighting set-ups have been tested yet.

## 1. Why the live upload said "face too small"

The rule is `MIN_FACE_WIDTH = 180` px, measured on the face found in the **uploaded file**, not on how large the
face looks on screen. Reasons it triggers: a phone photo sent through a messaging app (shrunk to ~1000 px, face
~150 px), a photo of a whole person, or a screenshot. The app scales every face to 512 px wide before measuring
texture, so a 90 px face would be stretched about 5.7 times and the measurements would describe the stretching,
not the skin. **The limit was not lowered.** What changed: the message now says the measured width and the
needed width ("it is 120 px wide and at least 180 px is needed") and advises moving closer or uploading the
original full-resolution file.

## 2. Simulated checks (`scripts/test_face_scenarios.py`, results in `evaluation/opencv/`)

Run 1: **the app's real thresholds** (`scenarios_app_thresholds.json`). The NASA face is about 90 px wide, so it
was upscaled 2.5x to reach the size limit; the upscaled photo is soft and is **correctly rejected as blurry**.
Result: 14 of 16 variants were rejected (blur for the upscaled copies, size for the small ones, two faces for the
side-by-side image). Two were **accepted**: the drawn "glasses" and the drawn cheek patch. The hard edges of the
drawn shapes raise the sharpness score, so a mostly soft photo passed the blur check. This is an artefact of
simulation, but it shows that the sharpness measure can be fooled by high-contrast edges.

Run 2: **diagnostic with relaxed size and blur limits for that run only** (`scenarios_relaxed_diagnostic.json`),
so the remaining checks can be seen. The app's real limits are untouched.

| Scenario (software-made) | Outcome (relaxed run) | Reading |
|---|---|---|
| Normal portrait | Accepted | |
| Face reduced to 40 % | Rejected: too small | Correct |
| Two faces side by side | Rejected: 2 faces | Correct |
| Dark (gamma 1.8) | Accepted, side-lighting warning | Fine |
| Very dark (gamma 3.5) | Accepted, colour-differs warning | Weak: a very dark photo passes with only a warning |
| Bright; warm colour cast | Accepted | Colour cast is not flagged |
| Strong side shadow | Accepted, **no warning** | **Gap** |
| Mild blur | Accepted | |
| Heavy blur | Rejected (landmarks not found) | Correct, by luck of the landmark step |
| Webcam-like (half size + noise + JPEG) | Rejected: too small | Typical 640 x 480 webcam faces may be under 180 px unless the person is close |
| Dark drawn "glasses" over the eyes | Accepted, **no warning** | **Gap** |
| Drawn "mask" over nose and mouth | Accepted with a warning | Warning only, not a rejection |
| Patch over one cheek | Accepted with a warning | Warning only |
| "Darker skin" colour edit | Accepted | A colour edit, **not** a real skin tone test |

## 3. Support matrix

| Case | Status | Basis |
|---|---|---|
| One front-facing face, 180 px or wider, sharp, even light | **Intended to work** | Live upload test with the NASA portrait on a test instance (relaxed limits) completed end to end |
| Small face (< 180 px) | **Rejected with explanation** | Verified |
| Blurry | **Rejected** | Verified (simulated) |
| Multiple faces | **Rejected** | Verified (simulated) |
| Strong shadow, glasses | **Unsupported / unreliable.** May be accepted without a warning | Simulated gap above |
| Face mask or hand over the face | **Unsupported.** Accepted with a warning at best; the acne model may grade the mask | Simulated |
| Very dark photos | **Weakly supported** | Simulated |
| Different skin tones | **Untested** with real photos | No consented photos; reliability of redness, shine and the spot check on darker skin is unknown |
| Webcam | **Untested** with a real camera (simulated camera only) | See section 4 |
| Head turned | **Rejected** when yaw ratio > 0.35 | Existing tests |
| Beards, make-up, children, older adults | **Untested** | |

## 4. Real webcam test (needs you)

A simulated camera is not equivalent to a real one: exposure, frame rate, permissions and resolution differ.

1. Run `run.bat`, open `http://127.0.0.1:5000/scanner` in Chrome or Edge (localhost is allowed to use the camera).
2. Allow the camera when asked. Sit facing a window, face filling about half the frame height.
3. Take a capture. Expected: either a results page, or a clear retake message.
4. Write down: camera resolution (Settings > Camera in Windows), the message you got, and whether results appeared.
5. Repeat with (a) lamp behind you, (b) glasses on, (c) mask on, (d) a second person in the frame, (e) a friend with
   a different skin tone who agrees in writing. Do not upload photos of anyone who has not agreed.
6. Fill the table in section 3 with what you saw.

## 5. Earlier browser walkthrough (15 Dec 2026, before the skin type model)

Performed in Chrome against a **test copy of the app on port 5001** with face-size and blur limits relaxed (the
running app on port 5000 was started before this session's code changes, so restart it with `run.bat`).

| Item | Result |
|---|---|
| Upload + consent + analysis of the NASA portrait | Worked: results page with face box, regions and measurements |
| Actual model inference | Acne model ran; the clear-skin check found 0 spots, so the grade was **withheld** with an explanation, and "Acne Model V1 (baseline)" with its measured 57 % was shown |
| Skin type | "model not available" (not trained) |
| Self-reported input | Choosing oily / mild persisted; skincare page showed "oily (self-reported), mild (self-reported)" |
| Landing, dashboard, results, skincare, diet, exercise, lifestyle, BMI, report, settings | All loaded (HTTP 200) |
| PDF | `POST /report/download` returned a valid PDF (`%PDF-`, 7 KB) |
| Tamil | Headings and menu were in Tamil; switched back to English |
| Dark mode | The app opened in dark theme and rendered correctly in screenshots; light-mode toggle not exercised separately |
| Overlays | Regions and face box drawn over the photo |
| **Not verified** | **Mobile layout**: the browser tool could not shrink the viewport (it stayed 1536 px), so mobile was **not** checked. **Webcam**: not tested. **The "accept / reject AI suggestion" box in the browser**: the portrait has no acne, so the grade was withheld and the box did not appear; it is covered by automated tests only. **Diet plan generation** (filling the form) was not run in the browser; the page loaded and the logic is covered by automated tests. |

Mobile check for you: open `http://127.0.0.1:5000` in Chrome, press F12, click the device icon, pick "iPhone 12", and
look at Upload, Results and Skincare for text cut off or buttons off-screen.

## 6. Testing with both models (16 December 2026)

Three different kinds of testing; **none of them is a real-world test**.

**Automated** (`pytest`, 223 passed): includes both real models running through the app on the NASA
portrait, with skincare, diet, exercise, lifestyle, dashboard, PDF and Tamil.

**Automated on dataset photos** (`scripts/check_app_pipeline.py`): the app logic on the 156 skin type
test photos with the real limits. 64 analysed, 92 rejected by the checks, no errors
([MODEL_EVALUATION.md](MODEL_EVALUATION.md)). Stock and web pictures, not photos taken by users.
The restarted app on port 5000 was also sent test-split photos over HTTP until five were analysed;
both models loaded and answered.

**Simulated browser** (headless Edge, test copy with relaxed size and blur limits, NASA portrait):

| Item | Result |
|---|---|
| Upload, consent, analysis, six charts | Worked |
| 14 pages in light and dark, desktop 1366 px | All loaded; no sideways scrolling |
| 14 pages at a 390 px phone size (emulated, not a real phone), light and dark | No sideways scrolling; menu opens |
| Tamil at phone size | **One defect found and fixed:** the home heading was 20 px too wide |
| Theme toggle | Switches and is remembered |
| Camera (Edge's fake test-pattern camera) | Camera started, frame captured and sent; the app correctly answered "No face was detected" |

**Still not tested:** a real webcam, a real phone, other browsers, consented photos of real users,
different skin tones, glasses, masks. PDF appearance was not checked by eye. The accept / reject box
cannot appear for skin type with this model (always uncertain); it is covered by automated tests only.
