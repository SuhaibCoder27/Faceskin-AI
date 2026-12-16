// Live webcam scanner using the browser's camera API.
(function () {
  const video = document.getElementById("video");
  const shot = document.getElementById("shot");
  const guide = document.getElementById("guide");
  const placeholder = document.getElementById("placeholder");
  const startButton = document.getElementById("start");
  const captureButton = document.getElementById("capture");
  const retakeButton = document.getElementById("retake");
  const ui = {
    consent: document.getElementById("consent"),
    button: document.getElementById("analyse"),
    errors: document.getElementById("errors"),
    loading: document.getElementById("loading"),
  };
  let stream = null;
  let photo = null;

  const show = (element, visible) => element.classList.toggle("d-none", !visible);
  const ready = () => { ui.button.disabled = !(photo && ui.consent.checked); };

  function stopCamera() {
    if (stream) stream.getTracks().forEach((track) => track.stop());
    stream = null;
  }

  async function startCamera() {
    ui.errors.classList.add("d-none");
    photo = null;
    ready();
    // The camera is only asked for after the user agrees.
    if (!ui.consent.checked) {
      showErrors(ui.errors, ["Please tick the consent box before starting the camera."]);
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showErrors(ui.errors, ["This browser cannot use the camera here. Open the app on http://127.0.0.1 or use photo upload."]);
      return;
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 960 } },
      });
    } catch (error) {
      const blocked = error.name === "NotAllowedError";
      showErrors(ui.errors, [blocked
        ? "Camera permission was denied. Allow it in the browser's address bar, or upload a photo."
        : "No usable camera was found. Please upload a photo instead."]);
      return;
    }
    video.srcObject = stream;
    await video.play();
    show(video, true);
    show(guide, true);
    show(placeholder, false);
    show(shot, false);
    show(startButton, false);
    show(captureButton, true);
    show(retakeButton, false);
  }

  function capture() {
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);   // saved without mirroring
    canvas.toBlob((blob) => {
      photo = blob;
      shot.src = URL.createObjectURL(blob);
      show(shot, true);
      show(video, false);
      show(guide, false);
      show(captureButton, false);
      show(retakeButton, true);
      stopCamera();
      ready();
    }, "image/jpeg", 0.95);
  }

  startButton.addEventListener("click", startCamera);
  retakeButton.addEventListener("click", startCamera);
  captureButton.addEventListener("click", capture);
  ui.consent.addEventListener("change", () => {
    if (!ui.consent.checked && stream) {
      stopCamera();
      show(video, false);
      show(placeholder, true);
      show(captureButton, false);
      show(startButton, true);
    }
    ready();
  });
  ui.button.addEventListener("click", () => sendPhoto(photo, "webcam.jpg", ui));
  window.addEventListener("pagehide", stopCamera);
})();
