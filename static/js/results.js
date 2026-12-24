// Interactive face viewer and charts on the results page.
(function () {
  const data = JSON.parse(document.getElementById("chart-data").textContent);
  const names = Object.keys(data.features);
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  // ---- layer switches ----
  document.querySelectorAll("[data-layer]").forEach((toggle) => {
    toggle.addEventListener("change", () => {
      document.querySelectorAll("." + toggle.dataset.layer).forEach((element) => element.classList.toggle("layer-hidden", !toggle.checked));
    });
  });
  // The picture can show the original, the lighting-corrected one, or only the skin that was measured.
  const image = document.getElementById("face-image");
  const corrected = document.getElementById("show-corrected");
  const measured = document.getElementById("show-measured");
  const refresh = () => {
    image.src = measured.checked ? image.dataset.measured : corrected.checked ? image.dataset.corrected : image.dataset.original;
  };
  corrected.addEventListener("change", refresh);
  measured.addEventListener("change", refresh);

  // ---- choose a region (on the face or with the buttons) to see its values ----
  function select(name) {
    document.querySelectorAll("[data-region]").forEach((el) => el.classList.toggle("selected", el.dataset.region === name));
    document.querySelectorAll("[data-chip]").forEach((el) => el.setAttribute("aria-pressed", el.dataset.chip === name));
    document.querySelectorAll("[data-region-panel]").forEach((panel) => { panel.hidden = panel.dataset.regionPanel !== name; });
  }
  document.querySelectorAll("[data-region]").forEach((element) => {
    element.addEventListener("click", () => select(element.dataset.region));
    element.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); select(element.dataset.region); }
    });
  });
  document.querySelectorAll("[data-chip]").forEach((chip) => chip.addEventListener("click", () => select(chip.dataset.chip)));
  select(names[0]);

  // ---- charts: drawn only when the details are opened (a closed <details> has no size) ----
  const charts = [];
  function drawCharts() {
    charts.splice(0).forEach((chart) => chart.destroy());
    Chart.defaults.color = css("--c-muted");
    Chart.defaults.borderColor = css("--c-line");
    Chart.defaults.font.family = css("--font-sans").split(",")[0].replace(/"/g, "");
    document.querySelectorAll("canvas[data-metric]").forEach((canvas) => {
      if (!canvas.offsetParent) return;
      charts.push(new Chart(canvas, {
        type: "bar",
        data: {
          labels: names.map((n) => data.labels[n]),
          datasets: [{ label: canvas.dataset.label, data: names.map((n) => data.features[n][canvas.dataset.metric]),
            backgroundColor: names.map((n) => css("--region-" + n)), borderRadius: 3 }],
        },
        options: { maintainAspectRatio: false, plugins: { legend: { display: false } } },
      }));
    });
  }
  document.querySelectorAll("details.disclosure").forEach((d) => d.addEventListener("toggle", () => d.open && drawCharts()));
  document.addEventListener("themechange", drawCharts);
})();
