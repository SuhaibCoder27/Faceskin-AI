# Scanning animation and sound

## What the person sees and hears
* After **Analyse** is pressed, the yellow scan line sweeps over the photo or camera preview (it already existed; it now also stops cleanly on cancel).
* The three status steps follow **real** progress: *sending* shows the real upload percentage, *analysing* starts when the server has received the photo, *done* only when the server has answered. Nothing is estimated and no measurement is shown before it exists.
* **Facial-region highlights are not drawn during the scan.** The regions only exist after the server has finished, so showing them earlier would be invented. They appear on the results page that opens next.
* A soft electronic hum (two quiet tones, a slow filter sweep that follows the moving line, a gentle pulse) plays at about 12 % volume with a 0.5 s fade in and a 0.25 s fade out. When the server answers, it stops and a short two-note tone (E5, A5) plays. The page opens about 0.35 s later **only if** the tone was playing; analysis itself is never delayed.
* A **Cancel analysis** button stops the request, the line and the sound.
* A small speaker button on the photo area turns the sound on or off. The choice is saved in this browser (`localStorage`, key `fs-scan-sound`). People whose system asks for reduced motion get the sound **off** until they switch it on.

## How it is built
* `static/js/scan-audio.js`: Web Audio API, generated on the fly. No audio files, no external services, no cost.
* One running hum at most (`if (run || ...) return`), so repeated scans cannot overlap.
* Every audio call is in a `try`/`catch`; a blocked autoplay or missing audio device is ignored and the analysis carries on silently.
* Starting only from the Analyse click satisfies browser autoplay rules (Chrome, Edge, Firefox, Safari and mobile browsers). `webkitAudioContext` is used where needed (older Safari).
* Everything is released: oscillators are stopped, nodes disconnected and the `AudioContext` closed after the fade (also on `pagehide`).
* The button labels and messages are translated into Tamil, Hindi and Telugu (machine-drafted).

## Tested
`tests/test_recommendation_engine.py` (static checks of volume, local generation, single start, stop on every outcome, markup on both pages) and a real-Chrome run recorded in the final report.

## Not tested
Real iPhone Safari and Firefox on Android were not available. The code uses only widely supported Web Audio calls, but those two were not run.
