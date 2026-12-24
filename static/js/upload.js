// Photo upload page: choose or drop a file, preview it, then analyse.
(function () {
  const input = document.getElementById("image");
  const zone = document.getElementById("drop-zone");
  const stage = zone;
  const preview = document.getElementById("preview");
  const empty = document.getElementById("stage-empty");
  const replace = document.getElementById("replace");
  const ui = {
    consent: document.getElementById("consent"), button: document.getElementById("analyse"),
    errors: document.getElementById("errors"), status: document.getElementById("status"), stage,
  };
  const maxBytes = Number(zone.dataset.maxMb) * 1024 * 1024;
  let chosen = null;
  const ready = () => { ui.button.disabled = !(chosen && ui.consent.checked); };

  function choose(file) {
    chosen = null;
    preview.hidden = true; empty.hidden = false; replace.hidden = true; 
    ui.errors.hidden = true;
    if (file && !["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      showErrors(ui.errors, [__("Please choose a JPG, PNG or WEBP image.")]);
    } else if (file && file.size > maxBytes) {
      showErrors(ui.errors, [__("The image must be smaller than {n} MB.").replace("{n}", zone.dataset.maxMb)]);
    } else if (file) {
      chosen = file;
      preview.src = URL.createObjectURL(file);
      preview.hidden = false; empty.hidden = true; replace.hidden = false; 
    }
    ready();
  }
  input.addEventListener("change", () => choose(input.files[0]));
  replace.addEventListener("click", () => input.click());
  document.getElementById("pick").addEventListener("click", () => input.click());
  ui.consent.addEventListener("change", ready);
  ["dragenter", "dragover"].forEach((type) => zone.addEventListener(type, (event) => { event.preventDefault(); zone.classList.add("dragging"); }));
  ["dragleave", "drop"].forEach((type) => zone.addEventListener(type, (event) => { event.preventDefault(); zone.classList.remove("dragging"); }));
  zone.addEventListener("drop", (event) => { input.files = event.dataTransfer.files; choose(event.dataTransfer.files[0]); });
  ui.button.addEventListener("click", () => sendPhoto(chosen, chosen.name, ui));
})();
