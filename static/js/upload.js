// Photo upload page: choose or drop a file, preview it, then analyse.
(function () {
  const input = document.getElementById("image");
  const zone = document.getElementById("drop-zone");
  const preview = document.getElementById("preview");
  const ui = {
    consent: document.getElementById("consent"),
    button: document.getElementById("analyse"),
    errors: document.getElementById("errors"),
    loading: document.getElementById("loading"),
  };
  const maxBytes = Number(zone.dataset.maxMb) * 1024 * 1024;
  let chosen = null;

  const ready = () => { ui.button.disabled = !(chosen && ui.consent.checked); };

  function choose(file) {
    chosen = null;
    preview.classList.add("d-none");
    ui.errors.classList.add("d-none");
    if (file && !["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      showErrors(ui.errors, ["Please choose a JPG, PNG or WEBP image."]);
    } else if (file && file.size > maxBytes) {
      showErrors(ui.errors, [`The image must be smaller than ${zone.dataset.maxMb} MB.`]);
    } else if (file) {
      chosen = file;
      preview.src = URL.createObjectURL(file);
      preview.classList.remove("d-none");
    }
    ready();
  }

  input.addEventListener("change", () => choose(input.files[0]));
  ui.consent.addEventListener("change", ready);
  ["dragenter", "dragover"].forEach((type) => zone.addEventListener(type, (event) => {
    event.preventDefault();
    zone.classList.add("dragging");
  }));
  ["dragleave", "drop"].forEach((type) => zone.addEventListener(type, (event) => {
    event.preventDefault();
    zone.classList.remove("dragging");
  }));
  zone.addEventListener("drop", (event) => choose(event.dataTransfer.files[0]));
  ui.button.addEventListener("click", () => sendPhoto(chosen, chosen.name, ui));
})();
