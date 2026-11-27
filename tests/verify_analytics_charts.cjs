/* Browser/data/visual regression checks. See docs/analytics_charts.md for setup. */
const fs = require('fs'), path = require('path'), assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const { default: AxeBuilder } = require(process.env.AXE_MODULE || '@axe-core/playwright');
const root = path.resolve(__dirname, '..');
const output = path.resolve(process.argv[2]);
const cases = JSON.parse(fs.readFileSync(path.join(output, 'cases.json'), 'utf8'));
const widths = [1440, 768, 390, 320];

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const context = await browser.newContext({ reducedMotion: 'reduce', hasTouch: true });
  const errors = [], results = [];
  let baseline = false, blockChart = false;
  await context.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.hostname !== 'charts.local') return route.abort();
    if (blockChart && url.pathname.includes('chart.umd')) return route.abort();
    const file = baseline && url.pathname.endsWith('/analytics_counts.js')
      ? path.join(root, 'tests/fixtures/analytics_counts_before_lines.js')
      : url.pathname.startsWith('/static/') ? path.join(root, 'app', url.pathname)
      : path.join(output, url.pathname + '.html');
    await route.fulfill({ path: file });
  });
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(error.message));
  async function visit(name) {
    await page.mouse.move(0, 0);
    await page.goto('http://charts.local/' + name, { waitUntil: 'networkidle' });
    await page.evaluate(() => document.fonts.ready);
  }
  try {
    for (const [name, fixture] of Object.entries(cases)) {
      if (process.env.CHART_CASES && !process.env.CHART_CASES.split(',').includes(name)) continue;
      await visit(name);
      if (!fixture.rows.length) {
        assert.equal(await page.locator('canvas').count(), 0, name);
        results.push({ name, empty: true });
        continue;
      }
      const fallback = ['financial-unknown', 'financial-large'].includes(name);
      if (fallback) {
        assert(await page.locator('#chart-panel').isHidden(), name);
        assert(await page.locator('#chart-fallback').isVisible(), name);
        results.push({ name, fallback: true });
        continue;
      }
      await page.waitForFunction(() => window.Chart && Chart.getChart('release-chart'));
      const plotted = await page.evaluate(() => {
        const c = Chart.getChart('release-chart');
        return { type: c.config.type, labels: c.data.labels, data: c.data.datasets.map(d => d.data),
          exact: c.data.datasets.map(d => d.exact), motion: c.options.animation,
          segments: c.data.datasets.map((_, i) => c.getDatasetMeta(i).dataset?.segments),
          gap: c.options.datasets.line.spanGaps,
          source: JSON.parse(document.getElementById('release-series').textContent) };
      });
      assert.equal(plotted.motion, false);
      assert.equal(plotted.type, ['company', 'country'].includes(fixture.family) ? 'bar' : 'line', name);
      if (fixture.family === 'genre' || fixture.family === 'financial') {
        const expected = fixture.family === 'genre' ? ['movie_count'] : ['total_reported_revenue', 'total_reported_budget'];
        expected.forEach((key, i) => {
          const values = plotted.labels.map(year => {
            const row = fixture.rows.find(row => row.release_year === year);
            return row?.[key] == null ? null : Number(row[key]);
          });
          assert.deepEqual(plotted.data[i], values, name + ' plotted ' + key);
        });
        assert.equal(plotted.gap, false);
        // Check the actual rendered table, not just the embedded chart payload.
        const table = await page.locator('.report-table tbody tr').evaluateAll(rows => rows.map(row =>
          Array.from(row.cells).map(cell => cell.innerText.replace(/[^\d.-]/g, ''))));
        fixture.rows.forEach((row, i) => {
          assert.equal(Number(table[i][0]), row.release_year);
          if (fixture.family === 'genre') assert.equal(Number(table[i][1]), row.movie_count);
          else for (const [col, key] of [[1, 'total_reported_revenue'], [2, 'total_reported_budget']]) {
            assert.equal(table[i][col] === '' ? null : Number(table[i][col]), row[key] == null ? null : Number(row[key]));
          }
        });
      } else {
        assert.deepEqual(plotted.data[0], fixture.rows.map(row => row.movie_count), name);
        const counts = await page.locator('.report-table tbody tr').evaluateAll(rows =>
          rows.slice(0, 5).map(row => Number(row.cells[2].innerText.replaceAll(',', ''))));
        assert.deepEqual(counts, plotted.data[0], name + ' table counts');
      }
      if (name === 'genre-single') assert.deepEqual(plotted.data, [[1496]]); // distinct from 42 rating contributors
      if (name.endsWith('-gap')) assert.equal(plotted.data[0][1], null);
      for (const width of widths) {
        await page.setViewportSize({ width, height: 1000 });
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, name + ' overflow ' + width);
        const geometry = await page.evaluate(() => {
          const c = Chart.getChart('release-chart');
          return { area: c.chartArea, points: c.data.datasets.flatMap((_, i) => c.getDatasetMeta(i).data.filter(p => !p.skip).map(p => ({ x: p.x, y: p.y }))),
            ticks: c.scales.y.ticks.map(t => t.label) };
        });
        assert(geometry.area.width > 80 && geometry.area.height > 120, name + ' readable plot ' + width);
        for (const point of geometry.points) {
          assert(point.x >= geometry.area.left - 1 && point.x <= geometry.area.right + 1, name);
          assert(point.y >= geometry.area.top - 1 && point.y <= geometry.area.bottom + 1, name);
        }
        if (fixture.family === 'financial') assert(geometry.ticks.every(label => /^[\d,]+$/.test(label)), name + ' full USD ticks');
        if (['genre-multi', 'financial', 'language'].includes(name)) {
          const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
          assert.deepEqual(axe.violations.map(v => ({ id: v.id, targets: v.nodes.map(n => n.target) })), [], name + ' axe ' + width);
          await page.locator('.report-chart-block').screenshot({ path: path.join(output, name + '-' + width + '.png') });
        }
      }
      // Actual mouse and touch events, including an index tooltip on the tiny single-year plot.
      await page.locator('#release-chart').scrollIntoViewIfNeeded();
      const target = await page.evaluate(() => {
        const c = Chart.getChart('release-chart'), rect = c.canvas.getBoundingClientRect();
        const point = c.getDatasetMeta(0).data.find(p => !p.skip).getCenterPoint();
        return { x: rect.left + point.x, y: rect.top + point.y };
      });
      for (const touch of [false, true]) {
        if (touch) await page.touchscreen.tap(target.x, target.y);
        else await page.mouse.move(target.x, target.y);
        await page.waitForFunction(() => Chart.getChart('release-chart').tooltip.opacity > 0);
        const tip = await page.evaluate(() => {
          const c = Chart.getChart('release-chart'), t = c.tooltip;
          return { text: [...t.title, ...t.body.flatMap(b => b.lines), ...t.afterBody].join(' '),
            x: t.x, y: t.y, width: t.width, height: t.height, chartWidth: c.width, chartHeight: c.height };
        });
        assert(tip.x >= -1 && tip.x + tip.width <= tip.chartWidth + 1, name + ' tooltip fits');
        const row = fixture.rows[0];
        if (fixture.family === 'financial') assert(tip.text.includes('US$' + BigInt(row.total_reported_revenue).toLocaleString('en-US')), name);
        else assert(tip.text.includes(row.movie_count.toLocaleString('en-US')), name);
        if (name === 'language-long') assert(tip.text.replace(/\s+/g, ' ').includes(row.spoken_language_name), 'full long tooltip label');
      }
      // Keyboard path to the exact, labelled table region stays available.
      await page.locator('.report-chart-toolbar a').focus();
      await page.keyboard.press('Enter');
      for (let step = 0; step < 4; step++) {
        if (await page.locator('.analytics-table').first().evaluate(e => document.activeElement === e)) break;
        await page.keyboard.press('Tab');
      }
      assert.equal(await page.locator('.analytics-table').first().evaluate(e => document.activeElement === e), true);
      results.push({ name, type: plotted.type, widths, tableAgreement: true, mouseAndTouch: true });
      console.log('Passed data, layout and interaction:', name);
    }
    // Same DOM and CSS: only chart rendering may differ in these before/after pairs.
    const visual = [];
    for (const name of ['genre-multi', 'financial', 'language', 'country', 'company']) {
      for (const width of [1440, 390]) {
        await page.setViewportSize({ width, height: 1000 });
        baseline = true; await visit(name);
        const controlsBefore = await page.locator('.report-controls').screenshot();
        const tableBefore = await page.locator('.analytics-table').first().screenshot();
        const chartBefore = await page.locator('#chart-panel').screenshot({ path: path.join(output, name + '-before-' + width + '.png') });
        baseline = false; await visit(name);
        assert((await page.locator('.report-controls').screenshot()).equals(controlsBefore), name + ' unchanged controls');
        assert((await page.locator('.analytics-table').first().screenshot()).equals(tableBefore), name + ' unchanged table');
        const chartAfter = await page.locator('#chart-panel').screenshot({ path: path.join(output, name + '-after-' + width + '.png') });
        if (name === 'company') assert.deepEqual(chartAfter, chartBefore, name + ' unchanged bar pixels');
        else assert.notDeepEqual(chartAfter, chartBefore, name + ' intended visual change');
        visual.push({ name, width, controlsAndTablesUnchanged: true, chartChanged: name !== 'company' });
      }
    }
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    for (const name of ['genre-multi', 'financial', 'language']) {
      await visit(name);
      const duration = await page.evaluate(() => Chart.getChart('release-chart').options.animation.duration);
      assert.equal(duration, 600);
      await page.waitForTimeout(650);
      assert.equal(await page.evaluate(() => Chart.getChart('release-chart').animating || false), false);
    }
    blockChart = true; await visit('financial');
    assert(await page.locator('#chart-fallback').isVisible());
    assert(await page.locator('.analytics-table').first().isVisible());
    assert.deepEqual(errors, []);
    fs.writeFileSync(path.join(output, 'chart-verification.json'), JSON.stringify({ results, visual, motion: '600 ms; disabled for reduced motion', errors }, null, 2));
    console.log('Passed visual regression, motion and no-Chart.js fallback.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
