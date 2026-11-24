/* Presentation only: preserve report labels, integer counts and chart orientation. */
(() => {
  if (!window.Chart) return;
  const panel = document.getElementById('chart-panel');
  const fallback = document.getElementById('chart-fallback');
  try {
    const theme = getComputedStyle(document.documentElement);
    const ink = theme.getPropertyValue('--ink').trim();
    const muted = theme.getPropertyValue('--muted').trim();
    const surface = theme.getPropertyValue('--surface').trim();
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const series = JSON.parse(document.getElementById('release-series').textContent);
    const categoryLabels = series.labels || series.companies;
    const horizontal = Boolean(categoryLabels);
    const datasets = series.budgetKnown
      ? [{ label: 'Known budget', data: series.budgetKnown, backgroundColor: '#b85a64' },
         { label: 'Known revenue', data: series.revenueKnown, backgroundColor: '#c7a88a' }]
      : [{ label: horizontal ? 'Movie associations' : 'Movies', data: series.counts, backgroundColor: '#b85a64' }];
    if (!datasets.every(s => s.data.every(Number.isSafeInteger))) return;
    // Tooltip titles wrap without removing any part of the stored label.
    const wrapTitle = (label, width) => {
      const words = String(label).match(new RegExp(`.{1,${width}}(?:\\s|$)|.{1,${width}}`, 'gu'));
      return words || [String(label)];
    };
    const ticks = { color: ink, padding: 8, font: { size: 12 } };
    const grid = { color: '#3e3939', drawTicks: false };
    const axisTitle = text => ({ display: true, text, color: muted, padding: 12, font: { size: 12 } });
    panel.hidden = false;
    new Chart(document.getElementById('release-chart'), {
      type: 'bar',
      data: { labels: categoryLabels || series.years, datasets },
      options: {
        responsive: true, maintainAspectRatio: false,
        // Bars grow from the baseline once; no motion when the user prefers less.
        animation: reduceMotion ? false : { duration: 600, easing: 'easeOutQuart' },
        color: ink,
        font: { family: theme.getPropertyValue('--sans').trim(), size: 12 },
        layout: { padding: { top: 12, right: 12 } },
        indexAxis: horizontal ? 'y' : 'x',
        datasets: { bar: { maxBarThickness: horizontal ? 32 : 52, borderRadius: 2, barPercentage: .8, categoryPercentage: .8 } },
        plugins: {
          legend: { display: datasets.length > 1, position: 'top', align: 'start', labels: { color: ink, boxWidth: 12, boxHeight: 12, padding: 20 } },
          tooltip: {
            backgroundColor: surface, titleColor: ink, bodyColor: ink,
            borderColor: '#817675', borderWidth: 1, padding: 12,
            titleFont: { size: 13 }, bodyFont: { size: 12 }, displayColors: datasets.length > 1,
            callbacks: { title(items) { return wrapTitle(items[0]?.label || '', this.chart.width < 500 ? 24 : 48); } }
          }
        },
        scales: horizontal ? {
          x: { beginAtZero: true, border: { display: false }, grid, ticks: { ...ticks, precision: 0, maxTicksLimit: 6, maxRotation: 0, autoSkip: true }, title: axisTitle('Movie associations') },
          y: { border: { display: false }, grid: { display: false }, ticks: { ...ticks, autoSkip: false, callback(value) {
            const label = this.getLabelForValue(value);
            const limit = this.chart.width < 500 ? 16 : 32;
            return label.length > limit ? label.slice(0, limit - 1) + '…' : label;
          } } }
        } : {
          x: { border: { display: false }, grid: { display: false }, ticks: { ...ticks, maxRotation: 0, autoSkip: true, maxTicksLimit: 10 }, title: axisTitle('Release year') },
          y: { beginAtZero: true, border: { display: false }, grid, ticks: { ...ticks, precision: 0, maxTicksLimit: 6 }, title: axisTitle('Movie count') }
        }
      }
    });
    fallback.hidden = true;
  } catch {
    // The exact HTML tables stay available even if chart setup fails.
    panel.hidden = true;
    fallback.hidden = false;
  }
})();
