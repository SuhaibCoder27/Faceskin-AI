// Saved plan: tick items without reloading. Without JavaScript each item has its own small form button.
(function () {
  const boxes = document.querySelectorAll("[data-activity]");
  if (!boxes.length) return;
  const token = document.querySelector('meta[name="csrf-token"]').content;
  const bar = (id, percent) => {
    const el = document.getElementById(id);
    if (el) { el.style.setProperty("--w", percent + "%"); el.parentElement.setAttribute("aria-valuenow", percent); }
  };
  boxes.forEach((box) => box.addEventListener("change", async () => {
    box.disabled = true;
    try {
      const body = new URLSearchParams({ done: box.checked ? "1" : "0" });
      const response = await fetch(box.dataset.url, { method: "POST", body, credentials: "same-origin",
        headers: { "X-CSRF-Token": token, "X-Requested-With": "fetch" } });
      const data = await response.json();
      if (!response.ok) { box.checked = !box.checked; alert(data.error || __("Could not save")); return; }
      bar("day-bar", data.day_percent); bar("week-bar", data.week_percent);
      const set = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
      set("day-pct", data.day_percent + "%"); set("week-pct", data.week_percent + "%");
      set("day-count", data.day_done + " / " + data.day_total); set("week-count", data.week_done + " / " + data.week_total);
    } catch (e) { box.checked = !box.checked; } finally { box.disabled = false; }
  }));
})();
