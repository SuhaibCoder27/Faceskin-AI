// Interactive face viewer and charts on the results page.
(function () {
  const data = JSON.parse(document.getElementById("chart-data").textContent);
  const names = Object.keys(data.features);
  const colours = { forehead: "#14b8a6", left_cheek: "#f59e0b", right_cheek: "#8b5cf6", nose: "#0ea5e9", chin: "#ec4899" };

  // ---- layer switches ----
  document.querySelectorAll("[data-layer]").forEach((toggle) => {
    toggle.addEventListener("change", () => {
      document.querySelectorAll("." + toggle.dataset.layer).forEach((element) => {
        element.classList.toggle("layer-hidden", !toggle.checked);
      });
    });
  });
  // The picture can show the original, the lighting-corrected one, or only the skin that was measured.
  const image = document.getElementById("face-image");
  const corrected = document.getElementById("show-corrected");
  const measured = document.getElementById("show-measured");
  const refresh = () => {
    image.src = measured.checked ? image.dataset.measured
      : corrected.checked ? image.dataset.corrected : image.dataset.original;
  };
  corrected.addEventListener("change", refresh);
  measured.addEventListener("change", refresh);

  // ---- click a region to see its values ----
  function select(name) {
    document.querySelectorAll("[data-region]").forEach((element) => {
      element.classList.toggle("selected", element.dataset.region === name);
    });
    document.querySelectorAll("[data-region-panel]").forEach((panel) => {
      panel.classList.toggle("d-none", panel.dataset.regionPanel !== name);
    });
  }
  document.querySelectorAll("[data-region]").forEach((element) => {
    element.addEventListener("click", () => select(element.dataset.region));
    element.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); select(element.dataset.region); }
    });
  });
  select(names[0]);

  // ---- charts ----
  const charts = [];
  function drawCharts() {
    charts.splice(0).forEach((chart) => chart.destroy());
    const style = getComputedStyle(document.documentElement);
    Chart.defaults.color = style.getPropertyValue("--fs-muted").trim();
    Chart.defaults.borderColor = style.getPropertyValue("--fs-border").trim();
    document.querySelectorAll("canvas[data-metric]").forEach((canvas) => {
      charts.push(new Chart(canvas, {
        type: "bar",
        data: {
          labels: names.map((n) => data.labels[n]),
          datasets: [{
            label: canvas.dataset.label,
            data: names.map((n) => data.features[n][canvas.dataset.metric]),
            backgroundColor: names.map((n) => colours[n]),
            borderRadius: 6,
          }],
        },
        options: { maintainAspectRatio: false, plugins: { legend: { display: false } } },
      }));
    });
  }
  drawCharts();
  document.addEventListener("themechange", drawCharts);
})();
