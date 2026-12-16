// Small features shared by every page.
(function () {
  const root = document.documentElement;

  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const next = root.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-bs-theme", next);
      localStorage.setItem("fs-theme", next);
      document.dispatchEvent(new CustomEvent("themechange"));
    });
  });

  document.querySelectorAll("[data-print]").forEach((button) => {
    button.addEventListener("click", () => window.print());
  });

  // Printable checklist: remember ticks for today, only in this browser.
  const boxes = document.querySelectorAll("[data-check]");
  if (boxes.length) {
    const key = "fs-checklist-" + new Date().toDateString();
    const ticked = JSON.parse(localStorage.getItem(key) || "[]");
    const progress = document.getElementById("checklist-progress");
    const update = () => {
      const done = [...boxes].filter((b) => b.checked);
      localStorage.setItem(key, JSON.stringify(done.map((b) => b.dataset.check)));
      progress.style.width = (100 * done.length) / boxes.length + "%";
      progress.parentElement.setAttribute("aria-valuenow", done.length);
    };
    boxes.forEach((box) => {
      box.checked = ticked.includes(box.dataset.check);
      box.addEventListener("change", update);
    });
    update();
  }
})();

// Send a photo to the server. Used by both the upload and the scanner page.
async function sendPhoto(blob, filename, ui) {
  const data = new FormData();
  data.append("image", blob, filename);
  data.append("consent", ui.consent.checked ? "yes" : "no");
  ui.errors.classList.add("d-none");
  ui.loading.classList.remove("d-none");
  ui.button.disabled = true;

  try {
    const response = await fetch("/analyse", {
      method: "POST",
      body: data,
      headers: { "X-CSRF-Token": document.querySelector('meta[name="csrf-token"]').content },
    });
    const answer = await response.json();
    if (answer.redirect) {
      window.location.href = answer.redirect;
      return;
    }
    showErrors(ui.errors, answer.errors, answer.retake);
  } catch (error) {
    showErrors(ui.errors, ["Could not reach the server. Check that it is running and try again."]);
  }
  ui.loading.classList.add("d-none");
  ui.button.disabled = false;
}

function showErrors(box, messages, retake) {
  box.textContent = "";
  const title = document.createElement("strong");
  title.textContent = retake ? "Please retake the photo" : "That did not work";
  const list = document.createElement("ul");
  list.className = "mb-0";
  (messages || ["Unknown error"]).forEach((message) => {
    const item = document.createElement("li");
    item.textContent = message;
    list.appendChild(item);
  });
  box.append(title, list);
  box.classList.remove("d-none");
}
