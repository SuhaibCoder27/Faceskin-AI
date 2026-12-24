// Translation helper: the page puts the translated JavaScript messages in <meta name="fs-i18n"> (English pages have none).
const __messages = (() => { try { return JSON.parse((document.querySelector('meta[name="fs-i18n"]') || {}).content || "{}"); } catch (e) { return {}; } })();
const __ = (text) => __messages[text] || text;
// Features shared by every page: theme, menu, reveal on scroll, tabs, checklist, photo upload.
(function () {
  const root = document.documentElement;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- theme ----
  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      localStorage.setItem("fs-theme", next);
      document.dispatchEvent(new CustomEvent("themechange"));
    });
  });

  // ---- header border once the page scrolls ----
  const header = document.querySelector(".site-header");
  const onScroll = () => header && header.classList.toggle("is-scrolled", window.scrollY > 8);
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // ---- mobile menu ----
  const toggle = document.querySelector(".menu-toggle");
  const sheet = document.getElementById("nav-sheet");
  if (toggle && sheet) {
    const setOpen = (open) => {
      sheet.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", open);
      toggle.querySelector("use").setAttribute("href", toggle.dataset.icons + (open ? "#i-close" : "#i-menu"));
      document.body.style.overflow = open ? "hidden" : "";
      if (open) sheet.querySelector("a").focus();
    };
    toggle.addEventListener("click", () => setOpen(!sheet.classList.contains("is-open")));
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && sheet.classList.contains("is-open")) { setOpen(false); toggle.focus(); }
    });
    window.matchMedia("(min-width: 900px)").addEventListener("change", (event) => event.matches && setOpen(false));
  }

  // ---- scroll reveal (content is visible without JavaScript) ----
  const items = document.querySelectorAll(".reveal");
  if (items.length && "IntersectionObserver" in window && !reduced) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) { entry.target.classList.add("is-visible"); observer.unobserve(entry.target); }
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    items.forEach((item) => observer.observe(item));
  } else {
    items.forEach((item) => item.classList.add("is-visible"));
  }

  // ---- anchor nav highlights the section being read ----
  const anchors = document.querySelectorAll(".anchor-nav a");
  if (anchors.length && "IntersectionObserver" in window) {
    const map = new Map([...anchors].map((a) => [a.getAttribute("href").slice(1), a]));
    const spy = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          anchors.forEach((a) => a.classList.remove("is-active"));
          map.get(entry.target.id).classList.add("is-active");
          map.get(entry.target.id).scrollIntoView({ block: "nearest", inline: "center" });
        }
      });
    }, { rootMargin: "-30% 0px -60% 0px" });
    map.forEach((_, id) => { const section = document.getElementById(id); if (section) spy.observe(section); });
  }

  // ---- day tabs (diet page) ----
  document.querySelectorAll("[data-tabs]").forEach((group) => {
    const buttons = group.querySelectorAll("[data-tab]");
    buttons.forEach((button) => button.addEventListener("click", () => {
      buttons.forEach((b) => b.setAttribute("aria-pressed", b === button));
      document.querySelectorAll("[data-panel]").forEach((panel) => {
        panel.classList.toggle("is-current", panel.dataset.panel === button.dataset.tab);
      });
    }));
  });

  // ---- print buttons ----
  document.querySelectorAll("[data-print]").forEach((button) => button.addEventListener("click", () => window.print()));

  // ---- daily checklist: ticks are remembered for today, in this browser only ----
  const boxes = document.querySelectorAll("[data-check]");
  if (boxes.length) {
    const key = "fs-checklist-" + new Date().toDateString();
    const ticked = JSON.parse(localStorage.getItem(key) || "[]");
    const progress = document.getElementById("checklist-progress");
    const update = () => {
      const done = [...boxes].filter((b) => b.checked);
      localStorage.setItem(key, JSON.stringify(done.map((b) => b.dataset.check)));
      progress.style.setProperty("--w", (100 * done.length) / boxes.length + "%");
      progress.parentElement.setAttribute("aria-valuenow", done.length);
    };
    boxes.forEach((box) => { box.checked = ticked.includes(box.dataset.check); box.addEventListener("change", update); });
    update();
  }
})();

// ---- photo upload, shared by the upload page and the scanner ----
// The status shown is real: bytes sent come from the upload itself, and "analysing"
// stays until the server answers. Nothing is shown as finished before that.
function sendPhoto(blob, filename, ui) {
  const data = new FormData();
  data.append("image", blob, filename);
  data.append("consent", ui.consent.checked ? "yes" : "no");
  ui.errors.hidden = true;
  ui.button.disabled = true;
  ui.status.hidden = false;
  const steps = [...ui.status.querySelectorAll("[data-step]")];
  const setStep = (name, text) => {
    let reached = false;
    steps.forEach((li) => {
      li.classList.toggle("is-active", li.dataset.step === name);
      li.classList.toggle("is-done", !reached && li.dataset.step !== name);
      if (li.dataset.step === name) reached = true;
    });
    ui.status.querySelector("[data-status-text]").textContent = text;
  };
  const stop = () => {
    ui.status.hidden = true;
    ui.stage && ui.stage.classList.remove("is-scanning");
    ui.button.disabled = false;
    window.ScanAudio && ScanAudio.stop();           // the scanning sound ends with the scan, whatever the outcome
  };
  setStep("upload", __("Sending your photo to this computer's server…"));
  ui.stage && ui.stage.classList.add("is-scanning");
  window.ScanAudio && ScanAudio.start();             // started by the Analyse click, so browsers allow it

  const request = new XMLHttpRequest();
  const cancel = ui.status.querySelector("[data-cancel-scan]");
  if (cancel) cancel.onclick = () => request.abort();
  request.open("POST", "/analyse");
  request.setRequestHeader("X-CSRF-Token", document.querySelector('meta[name="csrf-token"]').content);
  request.upload.onprogress = (event) => {
    if (event.lengthComputable) setStep("upload", __("Sending your photo…") + " " + Math.round((100 * event.loaded) / event.total) + "%");
  };
  request.upload.onload = () => setStep("analyse", __("Checking photo quality and measuring your skin regions…"));
  request.onload = () => {
    let answer = {};
    try { answer = JSON.parse(request.responseText); } catch (error) { /* handled below */ }
    if (answer.redirect) {
      setStep("done", __("Done. Opening your results…"));
      ui.stage && ui.stage.classList.remove("is-scanning");
      const played = window.ScanAudio && ScanAudio.complete();      // short soft tone; analysis itself is already finished
      if (played) setTimeout(() => { window.location.href = answer.redirect; }, 380);   // lets the 0.37 s tone finish; no delay when muted
      else window.location.href = answer.redirect;
      return;
    }
    stop();
    showErrors(ui.errors, answer.errors, answer.retake);
  };
  request.onabort = () => { stop(); showErrors(ui.errors, [__("Analysis cancelled.")]); };
  request.onerror = () => { stop(); showErrors(ui.errors, [__("Could not reach the server. Check that it is running and try again.")]); };
  request.send(data);
}

function showErrors(box, messages, retake) {
  box.textContent = "";
  const title = document.createElement("strong");
  title.textContent = retake ? __("Please retake the photo") : __("That did not work");
  const list = document.createElement("ul");
  (messages || [__("Unknown error")]).forEach((message) => {
    const item = document.createElement("li");
    item.textContent = message;
    list.appendChild(item);
  });
  box.append(title, list);
  box.hidden = false;
}
