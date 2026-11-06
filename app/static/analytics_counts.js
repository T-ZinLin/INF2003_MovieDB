(() => {
  if (!window.Chart) return;
  const series = JSON.parse(document.getElementById("release-series").textContent);
  const categoryLabels = series.labels || series.companies;
  const horizontal = Boolean(categoryLabels);
  const datasets = series.budgetKnown
    ? [{ label: "Known budget", data: series.budgetKnown, backgroundColor: "#a63c26" },
       { label: "Known revenue", data: series.revenueKnown, backgroundColor: "#345d50" }]
    : [{ label: horizontal ? "Movie associations" : "Movies", data: series.counts, backgroundColor: "#a63c26" }];
  if (!datasets.every(s => s.data.every(Number.isSafeInteger))) return;
  const panel = document.getElementById("chart-panel");
  panel.hidden = false;
  try {
    new Chart(document.getElementById("release-chart"), {
      type: "bar",
      data: {
        labels: categoryLabels || series.years, datasets
      },
      options: {
        responsive: true, maintainAspectRatio: false, animation: false,
        indexAxis: horizontal ? "y" : "x",
        plugins: { legend: { display: datasets.length > 1 } },
        scales: horizontal ? {
          x: { beginAtZero: true, ticks: { precision: 0 }, title: { display: true, text: "Movie associations" } },
          y: { ticks: { callback(value) {
            const label = this.getLabelForValue(value);
            return label.length > 18 ? label.slice(0, 17) + "…" : label;
          } } }
        } : {
          x: { title: { display: true, text: "Release year" } },
          y: { beginAtZero: true, ticks: { precision: 0 }, title: { display: true, text: "Movie count" } }
        }
      }
    });
    document.getElementById("chart-fallback").hidden = true;
  } catch {
    panel.hidden = true;
  }
})();
