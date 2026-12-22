// Weekly planner: remember which items are ticked, only in this browser.
(function () {
  const boxes = document.querySelectorAll("[data-plan-check]");
  if (!boxes.length) return;
  const key = "fs-weekly-plan";
  const saved = new Set(JSON.parse(localStorage.getItem(key) || "[]"));
  const bar = document.getElementById("plan-progress");
  const text = document.getElementById("plan-progress-text");
  const update = () => {
    const done = [...boxes].filter((b) => b.checked);
    localStorage.setItem(key, JSON.stringify(done.map((b) => b.dataset.planCheck)));
    const percent = Math.round((100 * done.length) / boxes.length);
    bar.style.setProperty("--w", percent + "%");
    bar.parentElement.setAttribute("aria-valuenow", percent);
    text.textContent = done.length + " of " + boxes.length + " done";
  };
  boxes.forEach((box) => { box.checked = saved.has(box.dataset.planCheck); box.addEventListener("change", update); });
  document.getElementById("plan-reset").addEventListener("click", () => {
    boxes.forEach((box) => { box.checked = false; });
    update();
  });
  update();
})();
