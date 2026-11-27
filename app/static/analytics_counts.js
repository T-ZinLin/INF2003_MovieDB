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
    const canvas = document.getElementById('release-chart');
    const kind = canvas.dataset.chartKind || 'bar';
    const lollipop = kind === 'lollipop';
    const line = kind === 'line';
    const country = canvas.dataset.family === 'country';
    const series = JSON.parse(document.getElementById('release-series').textContent);
    const categoryLabels = series.labels || series.companies;
    const horizontal = Boolean(categoryLabels);
    const monetary = Boolean(series.budgetTotals);
    const moneyFont = theme.getPropertyValue('--money').trim();
    if (monetary && document.fonts) await document.fonts.load('12px "Source Serif 4"');
    let labels = categoryLabels || series.years;
    const datasets = monetary
      ? [{ label: 'Reported revenue', data: series.revenueTotals, backgroundColor: '#dc9299', borderColor: '#dc9299', pointStyle: 'circle' },
         { label: 'Reported production budget', data: series.budgetTotals, backgroundColor: '#c7a88a', borderColor: '#c7a88a', borderDash: [6, 4], pointStyle: 'rectRot' }]
      : [{ label: horizontal ? 'Movie associations' : 'Qualifying releases', data: series.counts, backgroundColor: line || lollipop ? '#dc9299' : '#b85a64', borderColor: '#dc9299' }];
    if (monetary) {
      // Never silently round a large integer or draw an unknown amount as zero.
      if (!datasets.every(s => s.data.every(v => v === null ||
          (typeof v === 'string' && /^\d+(?:\.0+)?$/.test(v) && Number.isSafeInteger(Number(v)))))) return;
      datasets.forEach(s => { s.exact = s.data; s.data = s.data.map(v => v === null ? null : Number(v)); });
    } else if (!datasets.every(s => s.data.every(Number.isSafeInteger))) return;
    if (!labels?.length) return;
    const flagImages = country ? await Promise.all(
      JSON.parse(document.getElementById('country-flag-assets')?.textContent || '[]').map(async url => {
        if (!url) return null;
        const flag = new Image();
        flag.src = url;
        try { await flag.decode(); return flag; } catch { return null; }
      })) : [];
    const countryFlags = {
      id: 'country-flags',
      beforeDatasetsDraw(chart) {
        const { ctx, scales: { y } } = chart;
        ctx.save();
        flagImages.forEach((flag, i) => {
          if (!flag) return;
          // Native scale positions and reserved tick padding keep flags aligned
          // through resizing and animation, without overlaying names or bars.
          const top = y.getPixelForTick(i) - 9;
          ctx.drawImage(flag, y.right - 30, top, 24, 18);
          ctx.strokeStyle = '#817675';
          ctx.lineWidth = 1;
          ctx.strokeRect(y.right - 30, top, 24, 18);
        });
        ctx.restore();
      }
    };
    if (monetary && !datasets.some(s => s.data.some(v => v !== null))) {
      fallback.textContent = 'No reported monetary amounts to plot. See the detailed figures and reporting coverage below.';
      return;
    }
    if (line) {
      // Keep calendar spacing without manufacturing zero-valued observations.
      const years = series.years;
      const positions = new Map(years.map((year, index) => [year, index]));
      labels = Array.from({ length: years.at(-1) - years[0] + 1 }, (_, i) => years[0] + i);
      datasets.forEach(s => {
        s.data = labels.map(year => positions.has(year) ? s.data[positions.get(year)] : null);
        if (s.exact) s.exact = labels.map(year => positions.has(year) ? s.exact[positions.get(year)] : null);
      });
    }
    // The native PointElements retain Chart.js hit testing and tooltips.
    // This chart-local hook only draws stems at their animated coordinates.
    const stems = {
      id: 'language-stems',
      beforeDatasetsDraw(chart) {
        const { ctx, chartArea, scales } = chart;
        ctx.save();
        ctx.beginPath();
        ctx.rect(chartArea.left, chartArea.top, chartArea.width, chartArea.height);
        ctx.clip();
        ctx.strokeStyle = '#dc9299';
        ctx.lineWidth = 2;
        chart.getDatasetMeta(0).data.forEach(point => {
          if (point.skip) return;
          ctx.beginPath();
          ctx.moveTo(scales.x.getPixelForValue(0), point.y);
          ctx.lineTo(point.x, point.y);
          ctx.stroke();
        });
        ctx.restore();
      }
    };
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
    new Chart(canvas, {
      type: line || lollipop ? 'line' : 'bar',
      plugins: lollipop ? [stems] : country ? [countryFlags] : [],
      data: { labels, datasets },
      options: {
        responsive: true, maintainAspectRatio: false,
        // Preserve the short entrance and hover transition; reduced motion is immediate.
        animation: reduceMotion ? false : { duration: 600, easing: 'easeOutQuart' },
        transitions: { active: { animation: { duration: reduceMotion ? 0 : 150 } } },
        interaction: line || lollipop ? { mode: 'index', axis: horizontal ? 'y' : 'x', intersect: false } : { mode: 'nearest', intersect: true },
        color: ink,
        font: { family: theme.getPropertyValue('--sans').trim(), size: 12 },
        layout: { padding: { top: 12, right: 12 } },
        indexAxis: horizontal ? 'y' : 'x',
        datasets: {
          bar: { maxBarThickness: horizontal ? 32 : 52, borderRadius: 2, barPercentage: .8, categoryPercentage: .8 },
          line: { showLine: !lollipop, fill: false, tension: 0, spanGaps: false, borderWidth: 2,
            pointRadius: lollipop ? 5 : 4, pointHoverRadius: 7, pointHitRadius: 14,
            pointBorderWidth: 2, pointBorderColor: surface }
        },
        plugins: {
          legend: { display: line, position: 'top', align: 'start',
            labels: { color: ink, boxWidth: 26, boxHeight: 10, padding: 16 } },
          tooltip: {
            backgroundColor: surface, titleColor: ink, bodyColor: ink,
            borderColor: '#817675', borderWidth: 1, padding: 12,
            titleFont: { size: 13 }, bodyFont: { size: 12, ...(monetary ? { family: moneyFont } : {}) }, displayColors: datasets.length > 1,
            callbacks: {
              title(items) { return wrapTitle(items[0]?.label || '', this.chart.width < 500 ? 24 : 48); },
              afterBody(items) {
                if (!monetary || !items.length) return [];
                const index = items[0].dataIndex;
                return datasets.filter(s => s.exact[index] === null).flatMap(s =>
                  wrapTitle(s.label + ': Not reported', this.chart.width < 500 ? 22 : 48));
              },
              label(context) {
                if (monetary) {
                  const raw = context.dataset.exact[context.dataIndex];
                  return [...wrapTitle(context.dataset.label + ':', this.chart.width < 500 ? 22 : 48), raw === null ? 'Not available' : 'US$' + fullAmount(raw)];
                }
                return context.dataset.label + ': ' + Number(context.raw).toLocaleString('en-US');
              }
            }
          }
        },
        scales: horizontal ? {
          x: { type: 'linear', beginAtZero: true, grace: lollipop ? '8%' : 0, border: { display: false }, grid, ticks: { ...ticks, precision: 0, maxTicksLimit: 6, maxRotation: 0, autoSkip: true }, title: axisTitle('Movie associations') },
          y: { type: 'category', offset: true, title: lollipop ? axisTitle('Spoken language') : undefined, border: { display: false }, grid: { display: false }, ticks: { ...ticks, padding: country ? 38 : ticks.padding, autoSkip: false, callback(value) {
            const label = this.getLabelForValue(value);
            const limit = this.chart.width < 500 ? (lollipop || country ? 12 : 16) : 32;
            if (lollipop || country) {
              const lines = wrapTitle(label, limit);
              return lines.length > 3 ? [...lines.slice(0, 2), lines[2].trimEnd() + '…'] : lines;
            }
            return label.length > limit ? label.slice(0, limit - 1) + '…' : label;
          } } }
        } : {
          x: { type: 'category', offset: true, border: { display: false }, grid: { display: false }, ticks: { ...ticks, maxRotation: 0, autoSkip: true, maxTicksLimit: 10 }, title: axisTitle('Release year') },
          y: { beginAtZero: true, border: { display: false }, grid,
            ticks: { ...ticks, precision: 0, maxTicksLimit: monetary ? 4 : 6,
              ...(monetary ? { font: { size: 11, family: moneyFont }, callback: value => Number(value).toLocaleString('en-US', { maximumFractionDigits: 0, notation: 'standard' }) } : {}) },
            title: axisTitle(monetary ? 'Reported amounts (USD)' : 'Qualifying releases') }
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
