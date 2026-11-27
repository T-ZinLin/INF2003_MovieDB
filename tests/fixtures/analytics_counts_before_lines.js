/* Frozen pre-line-chart renderer, used only for visual regression comparisons. */
/* Monetary payloads stay exact decimal strings; only safe integers reach canvas. */
(async () => {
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
    const monetary = Boolean(series.budgetTotals);
    const moneyFont = theme.getPropertyValue('--money').trim();
    if (monetary && document.fonts) await document.fonts.load('12px "Source Serif 4"');
    const datasets = monetary
      ? [{ label: 'Reported revenue', data: series.revenueTotals, backgroundColor: '#b85a64' },
         { label: 'Reported budget', data: series.budgetTotals, backgroundColor: '#c7a88a' }]
      : [{ label: horizontal ? 'Movie associations' : 'Movies', data: series.counts, backgroundColor: '#b85a64' }];
    if (monetary) {
      // Never silently round a large integer or draw an unknown amount as zero.
      if (!datasets.every(s => s.data.every(v => v === null ||
          (typeof v === 'string' && /^\d+(?:\.0+)?$/.test(v) && Number.isSafeInteger(Number(v)))))) return;
      datasets.forEach(s => { s.exact = s.data; s.data = s.data.map(v => v === null ? null : Number(v)); });
    } else if (!datasets.every(s => s.data.every(Number.isSafeInteger))) return;
    const fullAmount = value => String(value).split('.')[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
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
            titleFont: { size: 13 }, bodyFont: { size: 12, ...(monetary ? { family: moneyFont } : {}) }, displayColors: datasets.length > 1,
            callbacks: {
              title(items) { return wrapTitle(items[0]?.label || '', this.chart.width < 500 ? 24 : 48); },
              label(context) {
                if (monetary) {
                  const raw = context.dataset.exact[context.dataIndex];
                  return [context.dataset.label + ':', raw === null ? 'Not available' : 'US$' + fullAmount(raw)];
                }
                return context.dataset.label + ': ' + Number(context.raw).toLocaleString('en-US');
              }
            }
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
          y: { beginAtZero: true, border: { display: false }, grid,
            ticks: { ...ticks, precision: 0, maxTicksLimit: monetary ? 4 : 6,
              ...(monetary ? { font: { size: 11, family: moneyFont }, callback: value => Number(value).toLocaleString('en-US', { maximumFractionDigits: 0, notation: 'standard' }) } : {}) },
            title: axisTitle(monetary ? 'Reported amounts (USD)' : 'Movie count') }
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
